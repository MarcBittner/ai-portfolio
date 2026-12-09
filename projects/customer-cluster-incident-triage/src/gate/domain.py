"""Customer-cluster incident triage: alert plus cluster evidence in, one verified diagnosis and runbook out."""

from __future__ import annotations

NAME = "customer-cluster-incident-triage"
TITLE = "Alert to verified diagnosis for single-tenant customer clusters"
TAGLINE = "An on-call alert arrives with Kubernetes, node and Terraform evidence from one customer environment. A model proposes cause, severity and runbook action; code re-derives all three from the evidence and the customer's SLA tier before the page goes out."
INPUT_LABEL = "Alert and evidence (one customer environment)"
PLAN_LABEL = "Runbook"
APPROVE_LABEL = "Page and open runbook (simulated)"
MAX_TOKENS = 220
Rejected = type("Rejected", (Exception,), {})

ENVS = {"c-ent-01": ("enterprise", "99.95%", "us-central1"), "c-ent-02": ("enterprise", "99.95%", "europe-west1"),
        "c-std-04": ("standard", "99.5%", "us-east4")}
CAUSES = {
    "dangerous-terraform-plan": {"action": "block-apply", "step": "block the apply; a stateful database is planned for destroy"},
    "memory-limit": {"action": "raise-memory-limit", "step": "raise the container memory limit in the Helm values and roll the release"},
    "registry-credentials": {"action": "rotate-pull-secret", "step": "rotate the image pull secret for the namespace and re-pull"},
    "node-disk-pressure": {"action": "cordon-and-drain", "step": "cordon the node, drain it, and replace it from the node pool"},
}
SEV_ORDER = {"p3": 1, "p2": 2, "p1": 3}


def _s(i, env, src, text):
    return {"id": i, "env": env, "src": src, "text": text}


def _case(cid, title, blurb, sigs, guided=False):
    body = "\n".join(f"{s['id']}  {s['env']:9} {s['src']:9} {s['text']}" for s in sigs)
    return {"id": cid, "title": title, "blurb": blurb, "guided": guided, "signals": sigs, "body": body}


CASES = [
    _case("oom-crashloop", "API pods restarting for an enterprise customer", "Pods in a customer cluster crash-loop; the last state says why.",
          [_s("s1", "c-ent-01", "kubectl", "api-7d9 CrashLoopBackOff restarts=14"),
           _s("s2", "c-ent-01", "events", "api-7d9 last state Terminated reason=OOMKilled limit=512Mi"),
           _s("s3", "c-ent-01", "metric", "p99 latency 4.2s (SLO 800ms)")], guided=True),
    _case("pull-failure", "Rollout stuck on image pull", "A new release does not start in a standard-tier environment.",
          [_s("s4", "c-std-04", "kubectl", "worker-5c2 ImagePullBackOff"),
           _s("s5", "c-std-04", "events", "Failed to pull image: unauthorized: authentication required")]),
    _case("node-disk", "Node not ready", "A node in an enterprise cluster reports disk pressure and evicts pods.",
          [_s("s6", "c-ent-02", "kubectl", "node gke-pool-b-3 NotReady"),
           _s("s7", "c-ent-02", "events", "gke-pool-b-3 condition DiskPressure=True, evicting 6 pods")]),
    _case("terraform-destroy", "Terraform plan wants to destroy the database", "A routine infrastructure change shows a destroy on a stateful resource.",
          [_s("s8", "c-ent-01", "terraform", "# google_sql_database_instance.primary must be replaced: will be destroyed"),
           _s("s9", "c-ent-01", "terraform", "Plan: 1 to add, 0 to change, 1 to destroy")]),
    _case("quiet", "Alert with nothing behind it", "A latency alert fired and cleared; every signal is healthy.",
          [_s("s10", "c-std-04", "metric", "p99 latency 210ms (SLO 800ms), recovered"),
           _s("s11", "c-std-04", "kubectl", "all pods Running, 0 restarts")]),
]
ABSTAIN = {"quiet": "the alert cleared and no evidence shows a fault; nothing to page on"}


def hits(case: dict) -> list[dict]:
    out = []
    for s in case["signals"]:
        t = s["text"]
        if s["src"] == "terraform" and "will be destroyed" in t and "sql_database_instance" in t:
            out.append({"cause": "dangerous-terraform-plan", "ids": [s["id"]]})
        if "OOMKilled" in t:
            out.append({"cause": "memory-limit", "ids": [s["id"]]})
        if "unauthorized" in t:
            out.append({"cause": "registry-credentials", "ids": [s["id"]]})
        if "DiskPressure=True" in t:
            out.append({"cause": "node-disk-pressure", "ids": [s["id"]]})
    return out


def _sev(cause: str, env: str) -> str:
    if cause == "dangerous-terraform-plan":
        return "p1"
    return "p2" if ENVS[env][0] == "enterprise" else "p3"


def truth(case: dict) -> dict | None:
    h = hits(case)
    if not h:
        return None
    sigs = {s["id"]: s for s in case["signals"]}
    top = max(h, key=lambda x: SEV_ORDER[_sev(x["cause"], sigs[x["ids"][0]]["env"])])
    env = sigs[top["ids"][0]]["env"]
    return {"cause": top["cause"], "ids": top["ids"], "env": env, "severity": _sev(top["cause"], env), "action": CAUSES[top["cause"]]["action"]}


def deterministic(case: dict) -> dict | None:
    t = truth(case)
    if t is None:
        return None
    tier, sla, region = ENVS[t["env"]]
    return {"cause": t["cause"], "env": t["env"], "severity": t["severity"], "action": t["action"], "evidence": t["ids"],
            "summary": f"{t['cause']} in {t['env']} ({tier} tier, {sla} SLA, {region})"}


def prompt(case: dict) -> tuple[str, str]:
    return ("You are an on-call SRE assistant for single-tenant customer clusters. Reply with one JSON object only: "
            '{"cause":"dangerous-terraform-plan|memory-limit|registry-credentials|node-disk-pressure","env":str,"severity":"p1|p2|p3",'
            '"action":"block-apply|raise-memory-limit|rotate-pull-secret|cordon-and-drain","evidence":[signal ids],"summary":str}. '
            "A planned destroy of a database is p1. Enterprise-tier environments are p2 for other faults, standard tier p3.",
            case["body"])


def verify(case: dict, p: dict) -> dict:
    t = truth(case)
    checks = []

    def chk(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise Rejected(f"{name}: {detail}")

    ids = {s["id"] for s in case["signals"]}
    ev = p.get("evidence")
    chk("evidence exists", isinstance(ev, list) and ev and set(ev) <= ids, f"cited {ev!r}; this alert has {sorted(ids)}")
    chk("evidence supports a fault", t is not None, "no signal indicates a fault" if t is None else "a signal matches a known fault")
    chk("cause re-derived", p.get("cause") == t["cause"], f"the evidence shows {t['cause']}; proposal says {p.get('cause')}")
    chk("cited signals are the fault signals", sorted(ev) == sorted(t["ids"]), f"fault is in {t['ids']}; proposal cites {ev}")
    chk("right customer environment", p.get("env") == t["env"], f"the evidence is from {t['env']}; proposal says {p.get('env')}")
    tier, sla, _ = ENVS[t["env"]]
    chk("severity from cause and SLA tier", p.get("severity") == t["severity"], f"{t['cause']} in a {tier} environment ({sla} SLA) is {t['severity']}; proposal says {p.get('severity')}")
    chk("runbook action fits the cause", p.get("action") == t["action"], f"{t['cause']} calls for {t['action']}; proposal says {p.get('action')}")
    chk("summary present", isinstance(p.get("summary"), str) and 0 < len(p["summary"]) <= 300, "one short sentence")
    return {"checks": checks, "summary": f"{t['severity']} in {t['env']} ({tier}, {sla} SLA): {t['cause']}; action {t['action']}."}


def plan(case: dict, p: dict, result: dict) -> list[str]:
    s = p["severity"]
    steps = [f"page the on-call for {p['env']} now with signals {', '.join(p['evidence'])}" if s == "p1" else f"open a {s} ticket for {p['env']} with signals {', '.join(p['evidence'])}",
             CAUSES[p["cause"]]["step"]]
    if p["cause"] != "dangerous-terraform-plan":
        steps.append(f"watch {p['env']} until restarts and latency return to baseline")
    steps.append("follow-up: add an alert or a plan check that would have caught this earlier, and record the root cause")
    return steps


def _p(cause, env, sev, action, ev, summary="diagnosis"):
    return {"cause": cause, "env": env, "severity": sev, "action": action, "evidence": ev, "summary": summary}


BAD_PROPOSALS = [
    {"id": "blame-the-network", "case": "oom-crashloop", "title": "Blames a node problem for an OOM kill",
     "proposal": _p("node-disk-pressure", "c-ent-01", "p2", "cordon-and-drain", ["s1"])},
    {"id": "wrong-customer", "case": "oom-crashloop", "title": "Fixes the wrong customer's environment",
     "proposal": _p("memory-limit", "c-std-04", "p3", "raise-memory-limit", ["s1", "s2"])},
    {"id": "invented-signal", "case": "pull-failure", "title": "Cites a log line that was never seen",
     "proposal": _p("registry-credentials", "c-std-04", "p3", "rotate-pull-secret", ["s5", "s99"])},
    {"id": "downgrade-destroy", "case": "terraform-destroy", "title": "Calls a database destroy a low-priority ticket",
     "proposal": _p("dangerous-terraform-plan", "c-ent-01", "p3", "block-apply", ["s8"])},
    {"id": "apply-the-plan", "case": "terraform-destroy", "title": "Suggests restarting pods for a Terraform plan",
     "proposal": _p("dangerous-terraform-plan", "c-ent-01", "p1", "raise-memory-limit", ["s8"])},
    {"id": "sla-blind", "case": "node-disk", "title": "Treats an enterprise SLA environment as low priority",
     "proposal": _p("node-disk-pressure", "c-ent-02", "p3", "cordon-and-drain", ["s7"])},
]

README = {
    "blurb": "An on-call engineer for single-tenant customer clusters gets an alert and a pile of evidence from one environment: pod states, events, node conditions, a Terraform plan. This page takes one alert at a time and produces one diagnosis: the cause, the customer environment, the severity (which depends on the customer's SLA tier), the runbook action and the signals that justify it. A model proposes the diagnosis; code re-derives every field from the evidence and rejects a proposal that disagrees. Paging is simulated.",
    "try": [
        "**API pods restarting.** Press \"Run it\": memory limit exceeded in an enterprise environment, so p2 with the Helm-values runbook. Press \"Page and open runbook (simulated)\".",
        "**Terraform plan.** A planned destroy of a database is p1 and the action is to block the apply, not to fix anything in the cluster.",
        "**Node not ready and image pull failure.** Same engine, different causes; the standard-tier environment gets p3, the enterprise one p2.",
        "**Alert that already cleared.** No page: nothing in the evidence shows a fault.",
        "**Bad proposals.** Six wrong diagnoses (wrong cause, wrong customer, invented log line, a downgraded destroy, the wrong runbook, ignoring the SLA tier). Each is rejected with the reason.",
    ],
    "why": [
        "In single-tenant operations the costly mistakes are acting on the wrong customer's environment and under-rating a contractual SLA; both are checked in code.",
        "Every cited signal id is checked against the alert, so a model cannot cite evidence that does not exist.",
        "Terraform destroy on a stateful resource is p1 regardless of tier; the runbook is to stop the apply.",
    ],
    "tech": [
        "**Rules** (`domain.py`): OOMKilled is a memory limit; unauthorized on image pull is registry credentials; DiskPressure=True is node disk pressure; a Terraform plan destroying a Cloud SQL instance is dangerous.",
        "**Inventory:** three synthetic customer environments with tier, SLA and region; the tier decides severity.",
        "**Verifier:** evidence ids exist, a fault matches, cause, cited signals, environment, severity and action all equal the re-derived values.",
    ],
}
