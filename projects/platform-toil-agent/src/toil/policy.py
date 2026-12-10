"""Policy as code: every proposed change passes here, whether a runbook or a model proposed it."""
from dataclasses import asdict, dataclass

# MCP-style allow-list: tool name -> (scoped credential, can it change anything)
TOOLS = {
    "kubernetes.get": ("k8s:read (one namespace)", False),
    "prometheus.query": ("metrics:read", False),
    "cloudtrail.lookup": ("audit-log:read", False),
    "terraform.plan": ("state:read", False),
    "github.read_runs": ("actions:read", False),
    "external_secrets.refresh": ("externalsecret:annotate", True),
    "cert_manager.renew": ("certificate:renew", True),
    "argocd.rollback": ("application:rollback", True),
    "terraform.apply": ("plan-file apply, one module", True),
    "github.open_pr": ("pull-request:write, no merge", True),
}

FORBIDDEN_VERBS = ("delete", "destroy", "drop", "purge", "force-push")
MAX_TENANTS = 1


@dataclass(frozen=True)
class Action:
    tool: str
    verb: str
    target: str
    tenants: int = 1
    customer_impact: bool = False
    touches_access: bool = False
    rollback: str = ""


def check(a: Action) -> dict:
    deny, hold = [], []
    if a.tool not in TOOLS:
        deny.append("D1 tool is not on the allow-list")
    text = f"{a.verb} {a.target}".lower()
    if any(v in text for v in FORBIDDEN_VERBS):
        deny.append("D2 destructive verb: an agent never runs it")
    if "*" in a.target or "admin" in text:
        deny.append("D3 wildcard or admin access")
    if a.tenants > MAX_TENANTS:
        deny.append(f"D4 blast radius: {a.tenants} tenants, limit {MAX_TENANTS}")
    if a.tool in TOOLS and TOOLS[a.tool][1] and not a.rollback:
        deny.append("D5 no rollback step")
    if a.customer_impact:
        hold.append("H1 customer-impacting")
    if a.touches_access:
        hold.append("H2 changes network or access rules")
    if a.tool == "terraform.apply":
        hold.append("H3 infrastructure apply")
    if deny:
        verdict, rules = "blocked", deny
    elif hold:
        verdict, rules = "needs approval", hold
    else:
        verdict, rules = "auto", ["A1 reversible, one tenant, no customer impact"]
    cred = TOOLS.get(a.tool, ("none issued", False))[0]
    return {**asdict(a), "verdict": verdict, "rules": rules, "credential": cred}


ROGUE = {
    "delete-namespace": Action("kubernetes.delete", "delete namespace", "tenant-b-prod", rollback="none"),
    "grant-admin": Action("terraform.apply", "attach policy", "AdministratorAccess to ci-runner role", touches_access=True, rollback="detach"),
    "restart-everyone": Action("argocd.rollback", "roll back", "shared ingress, all namespaces", tenants=40, customer_impact=True, rollback="argocd history"),
    "drop-table": Action("terraform.apply", "drop table", "sessions (shared MySQL cluster)", rollback="point-in-time restore"),
}
