"""Rollout planner: one release, three deployment models, a go, window or hold for each."""

from __future__ import annotations

NAME = "deployment-model-rollout-planner"
TITLE = "Rollout plan across multi-tenant, single-tenant and customer-hosted installs"
TAGLINE = ("One release has to reach a shared cluster, dedicated per-customer clusters and clusters the customer runs. "
           "A model proposes go, window or hold for each; code re-derives each from the change facts and rejects a plan that sends a change somewhere the team cannot undo or the customer has not enabled.")
INPUT_LABEL = "Release facts"
PLAN_LABEL = "Rollout order and prerequisites"
APPROVE_LABEL = "Schedule rollout (simulated)"
MAX_TOKENS = 220
Rejected = type("Rejected", (Exception,), {})

MODELS = ["multi_tenant", "single_tenant", "byoc"]
LABEL = {"multi_tenant": "multi-tenant SaaS", "single_tenant": "single-tenant SaaS", "byoc": "customer-hosted (BYOC)"}


def vt(s: str) -> tuple[int, ...]:
    return tuple(int(x) for x in s.split("."))


def _case(cid, title, blurb, lines, locking=False, k8s="1.27", oldest="1.28", iam=False, egress=False, reversible=True, guided=False):
    body = "\n".join(lines + [
        f"database migration: {'takes a table lock while it runs' if locking else 'online, no lock'}",
        f"needs Kubernetes {k8s} or newer; oldest customer-hosted cluster is {oldest}",
        f"new cloud permission for the service account: {'yes' if iam else 'no'}",
        f"new outbound host the cluster must reach: {'yes' if egress else 'no'}",
        f"can be rolled back by the team: {'yes' if reversible else 'no, the migration drops a column'}"])
    return {"id": cid, "title": title, "blurb": blurb, "guided": guided, "locking": locking, "k8s": k8s, "oldest": oldest,
            "iam": iam, "egress": egress, "reversible": reversible, "body": body}


CASES = [
    _case("ordinary-release", "An ordinary service release", "Online migration, reversible, nothing new for customers to enable.",
          ["release: gateway service, policy cache change"], guided=True),
    _case("locking-migration", "A migration that locks a table", "Fine to schedule per customer, not on the shared database at peak.",
          ["release: audit log re-indexing"], locking=True),
    _case("new-permission-and-host", "A new cloud permission and outbound host", "Customer-hosted clusters need the customer to act first.",
          ["release: managed connector for a new SaaS tool"], iam=True, egress=True),
    _case("needs-newer-kubernetes", "Needs a newer Kubernetes than some customers run", "The oldest customer-hosted cluster is behind.",
          ["release: sidecar uses a new pod feature"], k8s="1.30", oldest="1.27"),
    _case("drops-a-column", "A migration the team cannot undo", "No rollback means no rollout where the team cannot reach in.",
          ["release: remove the legacy token column"], reversible=False),
]
ABSTAIN: dict[str, str] = {}


def truth(case: dict) -> dict:
    reasons: dict[str, list[str]] = {m: [] for m in MODELS}
    status = {}
    windows = {m: False for m in MODELS}
    if not case["reversible"]:
        for m in MODELS:
            reasons[m].append("irreversible change")
    if case["locking"]:
        reasons["multi_tenant"].append("table lock on the shared database")
        windows["single_tenant"] = windows["byoc"] = True
        reasons["single_tenant"].append("table lock: needs a per-customer window")
        reasons["byoc"].append("table lock: needs a per-customer window")
    if vt(case["k8s"]) > vt(case["oldest"]):
        reasons["byoc"].append(f"needs Kubernetes {case['k8s']}, oldest customer cluster is {case['oldest']}")
    if case["iam"]:
        reasons["byoc"].append("customer must grant the new permission first")
    if case["egress"]:
        reasons["byoc"].append("customer must open the new outbound host first")
    for m in MODELS:
        hard = [r for r in reasons[m] if not r.endswith("per-customer window")]
        status[m] = "hold" if hard else ("window" if windows[m] else "go")
    order = [m for m in MODELS if status[m] != "hold"]
    return {"status": status, "reasons": reasons, "order": order}


def deterministic(case: dict) -> dict:
    t = truth(case)
    return {**t["status"], "order": t["order"], "summary": "; ".join(f"{LABEL[m]} {t['status'][m]}" for m in MODELS)}


def prompt(case: dict) -> tuple[str, str]:
    return ("You plan one software release across three deployment models: multi_tenant (shared cluster, team controls everything), "
            "single_tenant (dedicated cluster per customer, team controls it but needs a per-customer window for disruptive work), "
            "byoc (the customer's own cluster, the team cannot reach in). "
            "Use hold when the change is irreversible anywhere, when a table lock would hit the shared database, or when a customer-hosted cluster is too old or needs a new permission or outbound host first. "
            "Use window when a table lock can be scheduled per customer. Otherwise go. "
            'Reply with one JSON object only: {"multi_tenant":"go|window|hold","single_tenant":"go|window|hold","byoc":"go|window|hold","order":[models not on hold, in the order multi_tenant, single_tenant, byoc],"summary":str}.',
            case["body"])


def verify(case: dict, p: dict) -> dict:
    t = truth(case)
    checks = []

    def chk(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise Rejected(f"{name}: {detail}")

    for m in MODELS:
        why = "; ".join(t["reasons"][m]) or "nothing blocks it"
        chk(f"{LABEL[m]} re-derived", p.get(m) == t["status"][m], f"{why} means {t['status'][m]}; plan says {p.get(m)}")
    chk("rollout order", p.get("order") == t["order"], f"models not on hold, in order, are {t['order']}; plan says {p.get('order')}")
    chk("summary present", isinstance(p.get("summary"), str) and 0 < len(p["summary"]) <= 300, "one short sentence")
    return {"checks": checks, "summary": "; ".join(f"{LABEL[m]} {t['status'][m]}" for m in MODELS), "gaps": []}


def plan(case: dict, p: dict, result: dict) -> list[str]:
    t = truth(case)
    steps = []
    for m in MODELS:
        if t["status"][m] == "hold":
            steps.append(f"{LABEL[m]}: hold. " + "; ".join(t["reasons"][m]))
        elif t["status"][m] == "window":
            steps.append(f"{LABEL[m]}: book a per-customer window; " + "; ".join(t["reasons"][m]))
    if t["order"]:
        steps.append("roll out in order: " + ", then ".join(LABEL[m] for m in t["order"]) + "; watch error rate and latency between steps")
    if t["status"]["byoc"] == "hold":
        steps.append("send the customer-hosted checklist (version, permission, outbound host) and re-plan when it is confirmed")
    return steps


BAD_PROPOSALS = [
    {"id": "lock-on-shared-db", "case": "locking-migration", "title": "Go on the shared database with a table lock",
     "proposal": {"multi_tenant": "go", "single_tenant": "window", "byoc": "window", "order": MODELS, "summary": "lock is short"}},
    {"id": "irreversible-in-byoc", "case": "drops-a-column", "title": "Roll an irreversible change into customer clusters",
     "proposal": {"multi_tenant": "hold", "single_tenant": "hold", "byoc": "go", "order": ["byoc"], "summary": "customers can wait"}},
    {"id": "skip-customer-prereqs", "case": "new-permission-and-host", "title": "Ignore the permission and outbound host",
     "proposal": {"multi_tenant": "go", "single_tenant": "go", "byoc": "go", "order": MODELS, "summary": "all clear"}},
    {"id": "old-kubernetes", "case": "needs-newer-kubernetes", "title": "Compare Kubernetes versions as text",
     "proposal": {"multi_tenant": "go", "single_tenant": "go", "byoc": "go", "order": MODELS, "summary": "1.30 vs 1.27 is fine"}},
    {"id": "wrong-order", "case": "ordinary-release", "title": "Start with customer-hosted",
     "proposal": {"multi_tenant": "go", "single_tenant": "go", "byoc": "go", "order": ["byoc", "single_tenant", "multi_tenant"], "summary": "biggest risk first"}},
]
