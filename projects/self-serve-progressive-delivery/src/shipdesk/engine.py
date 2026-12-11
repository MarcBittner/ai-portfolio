"""Deploy checks, approval rules and the progressive rollout. Plain functions: no model decides anything here."""

import random

from .data import CHANGES, LOGS, SERVICES

STEPS = (5, 25, 50, 100)
MAX_ERROR_GAP = 1.0  # percentage points above stable
MAX_LATENCY_RATIO = 1.3
MAX_RESTARTS = 2
SICK_STABLE_ERRORS = 3.0  # stable above this means the cause is outside the change

CHECKS = (
    ("tests", "CI tests are green", lambda f: f["tests"], "Fix the failing tests."),
    ("migration", "Database change works with the old and new code at once", lambda f: f["migration"] != "rename_column",
     "Add the new column, write to both, backfill, and drop the old one in a later release."),
    ("probes", "Readiness and liveness probes are set", lambda f: f["probes"], "Add probes to the deployment."),
    ("limits", "Memory request and limit are set", lambda f: f["limits"], "Set requests and limits."),
    ("secrets", "Secrets come from the secret store", lambda f: not f["secret_in_env"], "Move the value to the secret store."),
    ("retry", "Queue jobs are safe to run twice", lambda f: f["retry_safe"], "Give each run an idempotency key so a retry cannot write the output table twice."),
)
FIXES = {"migration": {"migration": "add_column"}, "retry": {"retry_safe": True}, "tests": {"tests": True},
         "probes": {"probes": True}, "limits": {"limits": True}, "secrets": {"secret_in_env": False}}


def checks(facts: dict) -> list[dict]:
    return [{"id": i, "label": label, "ok": bool(test(facts)), "fix": fix} for i, label, test, fix in CHECKS]


def gate(facts: dict) -> str:
    if any(not c["ok"] for c in checks(facts)):
        return "blocked"
    return "needs_approval" if facts["permissions"] else "self_serve"


def _step_metrics(behaviour: str, step: int, rng: random.Random) -> dict:
    def arm():
        return {"errors": round(0.2 + rng.random() * 0.15, 2), "p95": 180 + rng.randrange(0, 20), "restarts": 0}

    stable, canary = arm(), arm()
    if behaviour == "errors":
        canary["errors"] = round(6.0 + rng.random(), 2)
    elif behaviour == "leak" and step >= 25:  # memory takes a while to fill, so the first step looks healthy
        canary["restarts"] = 4 + rng.randrange(0, 3)
        canary["p95"] = 340 + rng.randrange(0, 40)
    elif behaviour == "upstream_outage" and step >= 25:
        stable["errors"] = round(7.0 + rng.random(), 2)
        canary["errors"] = round(7.0 + rng.random(), 2)
    return {"stable": stable, "canary": canary}


def breaches(m: dict) -> list[str]:
    s, c, out = m["stable"], m["canary"], []
    if c["errors"] - s["errors"] > MAX_ERROR_GAP:
        out.append(f"errors {c['errors']}% on the new version against {s['errors']}% on the old")
    if c["p95"] > s["p95"] * MAX_LATENCY_RATIO:
        out.append(f"p95 latency {c['p95']} ms against {s['p95']} ms")
    if c["restarts"] > MAX_RESTARTS:
        out.append(f"{c['restarts']} container restarts")
    return out


def rollout(change: dict) -> dict:
    rng = random.Random(change["id"])
    steps = []
    for pct in STEPS:
        m = _step_metrics(change["behaviour"], pct, rng)
        if m["stable"]["errors"] > SICK_STABLE_ERRORS and not breaches(m):
            steps.append({"traffic": pct, **m, "result": "pause"})
            alike = f"old and new versions are failing alike ({m['stable']['errors']}% and {m['canary']['errors']}% errors)"
            return {"outcome": "paused", "steps": steps, "reason": f"{alike}: the cause is outside this change",
                    "action": "Held at this step. Rolling back would not help. On-call is told.", "logs": LOGS.get(change["behaviour"], [])}
        bad = breaches(m)
        steps.append({"traffic": pct, **m, "result": "rollback" if bad else "pass"})
        if bad:
            return {"outcome": "rolled_back", "steps": steps, "reason": "; ".join(bad),
                    "action": f"Traffic returned to the old version automatically. Only the {pct}% step saw the new one. Nobody had to be asked.", "logs": LOGS.get(change["behaviour"], [])}
    return {"outcome": "shipped", "steps": steps, "reason": "every step stayed within limits", "action": "New version serves all traffic.", "logs": []}


def pipeline(change: dict) -> str:
    svc = change["service"]
    pauses = "\n".join(f"        - setWeight: {p}\n        - analysis: {{templates: [{{templateName: errors-latency-restarts}}]}}" for p in STEPS[:-1])
    return f"""# .gitlab-ci.yml (generated)
stages: [test, checks, rollout]
test:      {{stage: test, script: [make test]}}
checks:    {{stage: checks, script: [platform check --change {change['id']}]}}
rollout:
  stage: rollout
  script:
    - kubectl argo rollouts set image {svc} app=$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA
    - kubectl argo rollouts status {svc}
  environment: production

# Kargo promotion (generated): a freight moves dev -> staging -> production only after the rollout analysis passes
apiVersion: kargo.akuity.io/v1alpha1
kind: Stage
metadata: {{name: production, namespace: {svc}}}
spec:
  requestedFreight:
    - origin: {{kind: Warehouse, name: {svc}}}
      sources: {{stages: [staging]}}
  verification:
    analysisTemplates: [{{name: errors-latency-restarts}}]

# Rollout strategy (generated)
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata: {{name: {svc}}}
spec:
  replicas: {SERVICES[svc]['replicas']}
  strategy:
    canary:
      steps:
{pauses}
"""


class ShipError(Exception):
    def __init__(self, message: str, status: int = 409):
        super().__init__(message)
        self.message, self.status = message, status


class Session:
    def __init__(self):
        self.facts = {cid: dict(c["facts"]) for cid, c in CHANGES.items()}
        self.results: dict[str, dict] = {}
        self.approvals: dict[str, str] = {}
        self.audit: list[str] = []
        self.notes = 0

    def view(self, cid: str) -> dict:
        if cid not in CHANGES:
            raise ShipError("unknown change", 404)
        c, f = CHANGES[cid], self.facts[cid]
        return {"id": cid, "title": c["title"], "author": c["author"], "service": c["service"], "about": SERVICES[c["service"]],
                "checks": checks(f), "gate": gate(f), "permissions": f["permissions"], "approved_by": self.approvals.get(cid),
                "rollout": self.results.get(cid), "pipeline": pipeline(c)}

    def fix(self, cid: str) -> None:
        failed = [c["id"] for c in self.view(cid)["checks"] if not c["ok"]]
        if not failed:
            raise ShipError("nothing to fix")
        for check in failed:
            self.facts[cid].update(FIXES[check])
        self.audit.append(f"{cid}: author applied the suggested fix ({', '.join(failed)})")

    def approve(self, cid: str, who: str) -> None:
        v, who = self.view(cid), who.strip()
        if v["gate"] != "needs_approval":
            raise ShipError("this change does not take an approval" if v["gate"] == "self_serve" else "fix the failed checks first")
        if not who:
            raise ShipError("name the person approving", 422)
        if "agent" in who.lower() or "bot" in who.lower():
            self.audit.append(f"{cid}: refused approval from {who}")
            raise ShipError("an agent cannot approve new access: a person has to", 403)
        self.approvals[cid] = who
        self.audit.append(f"{cid}: {who} approved {', '.join(v['permissions'])}")

    def ship(self, cid: str) -> None:
        v = self.view(cid)
        if v["rollout"]:
            raise ShipError("already shipped in this session")
        if v["gate"] == "blocked":
            raise ShipError("deploy checks failed: nothing was released")
        if v["gate"] == "needs_approval" and not v["approved_by"]:
            raise ShipError(f"this change asks for new access, so a person on the {v['about']['owner']} has to approve it", 403)
        self.results[cid] = rollout(CHANGES[cid])
        self.audit.append(f"{cid}: {self.results[cid]['outcome'].replace('_', ' ')} ({self.results[cid]['reason']})")

    def snapshot(self) -> dict:
        queue = []
        for cid, c in CHANGES.items():
            r = self.results.get(cid)
            queue.append({"id": cid, "title": c["title"], "author": c["author"], "service": c["service"], "state": r["outcome"] if r else gate(self.facts[cid])})
        done = list(self.results)
        return {"queue": queue, "audit": self.audit,
                "tally": {"released": len(done), "without_a_person": sum(1 for c in done if c not in self.approvals),
                          "rolled_back": sum(1 for r in self.results.values() if r["outcome"] == "rolled_back")}}
