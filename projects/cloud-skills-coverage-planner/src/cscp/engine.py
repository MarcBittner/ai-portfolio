from __future__ import annotations

import math
from itertools import combinations

CERTS: dict[str, dict] = {
    "aws-saa": {"name": "AWS Solutions Architect Associate", "weeks": 8,
                "skills": ["aws-architecture", "aws-security", "aws-resilience", "aws-cost", "aws-networking"]},
    "aws-dop": {"name": "AWS DevOps Engineer Professional", "weeks": 12,
                "skills": ["aws-delivery", "aws-iac", "aws-resilience", "aws-monitoring", "aws-incident", "aws-security"]},
    "aws-sysops": {"name": "AWS SysOps Administrator", "weeks": 8,
                   "skills": ["aws-monitoring", "aws-resilience", "aws-delivery", "aws-security", "aws-networking"]},
    "cka": {"name": "Certified Kubernetes Administrator", "weeks": 8,
            "skills": ["k8s-cluster", "k8s-workloads", "k8s-networking", "k8s-storage", "k8s-troubleshoot"]},
    "ckad": {"name": "Certified Kubernetes Application Developer", "weeks": 6,
             "skills": ["k8s-workloads", "k8s-observability", "k8s-config-security", "k8s-networking"]},
    "tf-assoc": {"name": "Terraform Associate", "weeks": 4, "skills": ["tf-modules", "tf-state", "tf-workflow", "aws-iac"]},
    "sre-found": {"name": "SRE Foundation", "weeks": 3, "skills": ["sre-slo", "sre-incident", "aws-monitoring"]},
}

SKILLS: dict[str, str] = {
    "aws-architecture": "AWS system design", "aws-security": "AWS security and IAM", "aws-resilience": "AWS resilience and recovery",
    "aws-cost": "AWS cost control", "aws-networking": "AWS networking", "aws-delivery": "AWS CI/CD delivery",
    "aws-iac": "AWS infrastructure as code", "aws-monitoring": "AWS monitoring and logging", "aws-incident": "AWS incident response",
    "k8s-cluster": "Kubernetes cluster operation", "k8s-workloads": "Kubernetes workloads", "k8s-networking": "Kubernetes networking",
    "k8s-storage": "Kubernetes storage", "k8s-troubleshoot": "Kubernetes troubleshooting", "k8s-observability": "Kubernetes observability",
    "k8s-config-security": "Kubernetes config and security", "tf-modules": "Terraform modules", "tf-state": "Terraform state",
    "tf-workflow": "Terraform workflow", "sre-slo": "SLOs and error budgets", "sre-incident": "Incident management",
}

SEVERITY = {"high": 3, "medium": 2, "low": 1}


def validate(data: dict) -> dict:
    if not isinstance(data, dict) or not isinstance(data.get("components"), list) or not isinstance(data.get("team"), list):
        raise ValueError("expected an object with 'components' and 'team' lists")
    names = set()
    for c in data["components"]:
        if not isinstance(c, dict) or not c.get("name") or c["name"] in names:
            raise ValueError("every component needs a unique name")
        names.add(c["name"])
        for s in c.get("skills", []):
            if s not in SKILLS:
                raise ValueError(f"unknown skill '{s}' on {c['name']}")
        if c.get("criticality", 2) not in (1, 2, 3):
            raise ValueError(f"criticality of {c['name']} must be 1, 2 or 3")
    for m in data["team"]:
        if not isinstance(m, dict) or not m.get("name"):
            raise ValueError("every team member needs a name")
        for k in ("certs", "studying"):
            for cid in m.get(k, []):
                if cid not in CERTS:
                    raise ValueError(f"unknown certification '{cid}' for {m['name']}")
    return data


def holders(team: list[dict], extra: dict[str, list[str]] | None = None) -> dict[str, list[str]]:
    out: dict[str, set[str]] = {s: set() for s in SKILLS}
    for m in team:
        for cid in m.get("certs", []):
            for s in CERTS[cid]["skills"]:
                out[s].add(m["name"])
    for who, cids in (extra or {}).items():
        for cid in cids:
            for s in CERTS[cid]["skills"]:
                out[s].add(who)
    return {s: sorted(v) for s, v in out.items()}


def design_findings(components: list[dict]) -> list[dict]:
    found = []
    for c in components:
        n, crit = c["name"], c.get("criticality", 2)
        if c.get("stateful") and not c.get("multi_az"):
            found.append({"rule": "DS-HA-001", "component": n, "severity": "high" if crit == 3 else "medium",
                          "text": f"{n} holds state in a single zone"})
        if not c.get("iac"):
            found.append({"rule": "DS-IAC-001", "component": n, "severity": "medium", "text": f"{n} is not defined as code"})
        if not c.get("alarms"):
            found.append({"rule": "DS-OBS-001", "component": n, "severity": "high" if crit == 3 else "medium",
                          "text": f"{n} has no alarms"})
        if c.get("shared_with"):
            found.append({"rule": "DS-BND-001", "component": n, "severity": "medium",
                          "text": f"{n} shares its datastore with {', '.join(c['shared_with'])}"})
    found.sort(key=lambda f: (-SEVERITY[f["severity"]], f["component"], f["rule"]))
    return found


def coverage(data: dict, extra: dict[str, list[str]] | None = None) -> dict:
    h = holders(data["team"], extra)
    rows, gaps = [], []
    for c in data["components"]:
        crit = c.get("criticality", 2)
        for s in c.get("skills", []):
            n = len(h[s])
            state = "uncovered" if n == 0 else "single-person" if n == 1 else "covered"
            risk = 0 if state == "covered" else crit * (3 if state == "uncovered" else 1)
            rows.append({"component": c["name"], "skill": s, "label": SKILLS[s], "holders": h[s], "state": state, "risk": risk})
            if risk:
                gaps.append({"component": c["name"], "skill": s, "state": state, "risk": risk})
    return {"rows": rows, "gaps": gaps, "risk": sum(g["risk"] for g in gaps), "holders": h}


def plan(data: dict, max_steps: int = 6) -> list[dict]:
    team = data["team"]
    extra: dict[str, list[str]] = {}
    steps = []
    current = coverage(data)
    for _ in range(max_steps):
        if current["risk"] == 0:
            break
        best = None
        for m in team:
            have = set(m.get("certs", [])) | set(extra.get(m["name"], []))
            for cid in CERTS:
                if cid in have:
                    continue
                trial = {k: list(v) for k, v in extra.items()}
                trial.setdefault(m["name"], []).append(cid)
                after = coverage(data, trial)["risk"]
                gain = current["risk"] - after
                if gain <= 0:
                    continue
                started = cid in m.get("studying", [])
                weeks = CERTS[cid]["weeks"] * (0.5 if started else 1)
                key = (gain / weeks, gain, -CERTS[cid]["weeks"], m["name"], cid)
                if best is None or key > best[0]:
                    best = (key, m["name"], cid, gain, after, weeks, started)
        if best is None:
            break
        _, who, cid, gain, after, weeks, started = best
        extra.setdefault(who, []).append(cid)
        steps.append({"person": who, "cert": cid, "cert_name": CERTS[cid]["name"], "risk_before": current["risk"],
                      "risk_after": after, "risk_removed": gain, "weeks": math.ceil(weeks), "already_studying": started})
        current = coverage(data, extra)
    return steps


def verify_plan(data: dict, steps: list[dict]) -> dict:
    extra: dict[str, list[str]] = {}
    for s in steps:
        extra.setdefault(s["person"], []).append(s["cert"])
    after = coverage(data, extra)
    return {"risk_before": coverage(data)["risk"], "risk_after": after["risk"], "remaining_gaps": after["gaps"]}


def cheapest_cover(data: dict) -> list[str]:
    needed = {g["skill"] for g in coverage(data)["gaps"]}
    ids = list(CERTS)
    for k in range(1, len(ids) + 1):
        ok = [c for c in combinations(ids, k) if needed <= {s for i in c for s in CERTS[i]["skills"]}]
        if ok:
            return list(min(ok, key=lambda c: sum(CERTS[i]["weeks"] for i in c)))
    return []


def analyze(data: dict) -> dict:
    validate(data)
    cov = coverage(data)
    steps = plan(data)
    return {"coverage": cov, "findings": design_findings(data["components"]), "plan": steps,
            "verify": verify_plan(data, steps), "team_wide_minimum": cheapest_cover(data)}


SAMPLE = {
    "platform": "Order platform (synthetic)",
    "components": [
        {"name": "eks-prod", "kind": "EKS cluster", "criticality": 3, "multi_az": True, "iac": True, "alarms": True,
         "skills": ["k8s-cluster", "k8s-workloads", "k8s-networking", "k8s-troubleshoot", "aws-networking"]},
        {"name": "orders-db", "kind": "RDS PostgreSQL", "criticality": 3, "stateful": True, "multi_az": False, "iac": True,
         "alarms": True, "shared_with": ["billing-api"], "skills": ["aws-resilience", "aws-security", "aws-architecture"]},
        {"name": "vpc-core", "kind": "VPC and transit", "criticality": 3, "iac": True, "alarms": False,
         "skills": ["aws-networking", "aws-security", "tf-modules"]},
        {"name": "terraform-state", "kind": "Terraform state and modules", "criticality": 2, "iac": True, "alarms": False,
         "skills": ["tf-state", "tf-modules", "tf-workflow"]},
        {"name": "release-pipeline", "kind": "CI/CD", "criticality": 2, "iac": False, "alarms": True,
         "skills": ["aws-delivery", "aws-iac", "k8s-config-security"]},
        {"name": "observability", "kind": "metrics, logs, SLOs", "criticality": 2, "iac": True, "alarms": True,
         "skills": ["aws-monitoring", "sre-slo", "k8s-observability"]},
        {"name": "on-call", "kind": "incident process", "criticality": 3, "iac": True, "alarms": True,
         "skills": ["sre-incident", "aws-incident"]},
        {"name": "cost-guardrails", "kind": "budgets and tagging", "criticality": 1, "iac": True, "alarms": False,
         "skills": ["aws-cost"]},
    ],
    "team": [
        {"name": "Ana", "certs": ["aws-saa", "tf-assoc"], "studying": ["aws-dop"]},
        {"name": "Ben", "certs": ["cka"], "studying": ["ckad"]},
        {"name": "Chen", "certs": ["aws-sysops"], "studying": []},
        {"name": "Dara", "certs": ["ckad", "tf-assoc"], "studying": ["sre-found"]},
        {"name": "Eli", "certs": [], "studying": ["aws-saa"]},
    ],
}
