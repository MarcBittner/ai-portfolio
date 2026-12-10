"""Environment requests, guardrails and the fleet. Every verdict here is plain code."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

from .library import SCENARIOS

PURPOSES = {
    "customer-call": {"label": "Customer call", "max_hours": 8, "cap": 25.0},
    "practice": {"label": "New hire practice", "max_hours": 24, "cap": 20.0},
    "interview": {"label": "Interview candidate's final demo", "max_hours": 4, "cap": 12.0},
    "booth": {"label": "Booth or webinar", "max_hours": 72, "cap": 250.0},
}
PER_USER_LIMIT = 2
MONTHLY_BUDGET = 900.0
SPENT_SO_FAR = 612.0
BASE_HOURLY = 0.20


class EnvError(ValueError):
    pass


@dataclass(frozen=True)
class Request:
    user: str
    purpose: str
    scenarios: tuple[str, ...]
    hours: int
    gpu_approver: str = ""


def slug(text: str) -> str:
    out = "".join(c if c.isalnum() else "-" for c in text.lower()).strip("-")
    while "--" in out:
        out = out.replace("--", "-")
    return out[:20].strip("-") or "user"


def plan(req: Request, active_for_user: int = 0, committed: float = 0.0) -> dict:
    if req.purpose not in PURPOSES:
        raise EnvError("unknown purpose")
    ids = list(dict.fromkeys(req.scenarios))
    if not ids or any(i not in SCENARIOS for i in ids):
        raise EnvError("pick at least one scenario from the library")
    if not 1 <= req.hours <= 720:
        raise EnvError("hours must be between 1 and 720")
    rules = PURPOSES[req.purpose]
    picked = [SCENARIOS[i] for i in ids]
    hourly = round(BASE_HOURLY + sum(s.hourly for s in picked), 2)
    cost = round(hourly * req.hours, 2)
    remaining = round(MONTHLY_BUDGET - SPENT_SO_FAR - committed, 2)
    gpu = any(s.hardware == "gpu" for s in picked)

    findings = []
    if req.hours > rules["max_hours"]:
        findings.append({"rule": "expiry", "text": f"{rules['label']} environments expire within {rules['max_hours']} hours; {req.hours} were asked for.",
                         "fix": f"{rules['max_hours']} hours"})
    if cost > rules["cap"]:
        findings.append({"rule": "cost-cap", "text": f"Estimated ${cost:.2f} is over the ${rules['cap']:.0f} cap for this purpose.",
                         "fix": f"{max(1, int(rules['cap'] // hourly))} hours"})
    if cost > remaining:
        findings.append({"rule": "team-budget", "text": f"Estimated ${cost:.2f} is more than the ${remaining:.2f} left in this month's team budget.",
                         "fix": "shorten it or tear down another environment"})
    if gpu and not req.gpu_approver.strip():
        findings.append({"rule": "gpu-approval", "text": "Real GPU hardware needs a named approver.", "fix": "add an approver"})
    elif gpu and slug(req.gpu_approver) == slug(req.user):
        findings.append({"rule": "gpu-approval", "text": "You cannot approve your own GPU request.", "fix": "a different approver"})
    if active_for_user >= PER_USER_LIMIT:
        findings.append({"rule": "per-user", "text": f"{req.user} already has {active_for_user} environments running; the limit is {PER_USER_LIMIT}.",
                         "fix": "tear one down"})

    safe_hours = min(req.hours, rules["max_hours"], max(1, int(rules["cap"] // hourly)))
    name = f"demo-{slug(req.user)}-{ids[0]}"
    return {
        "name": name, "url": f"https://{name}.demos.example.internal", "allowed": not findings, "findings": findings,
        "safe_hours": safe_hours, "hours": req.hours, "hourly": hourly, "cost": cost, "cap": rules["cap"], "budget_left": remaining,
        "ready_minutes": 2 + max(s.ready_minutes for s in picked), "scenarios": ids,
        "isolation": ["its own tenant cluster", "default-deny network policy", "resource quota", "single sign-on limited to this user"],
        "license": f"trial licence attached automatically, expires with the environment after {req.hours} h",
        "manifests": manifests(name, req, picked),
    }


def manifests(name: str, req: Request, picked: list) -> str:
    gpu = any(s.hardware == "gpu" for s in picked)
    keys = "\n".join(f"    - {k}" for s in picked for k in s.values)
    apps = "\n".join(f"        - scenario: {s.id}" for s in picked)
    return f"""apiVersion: v1
kind: Namespace
metadata:
  name: {name}
  labels: {{owner: {slug(req.user)}, purpose: {req.purpose}}}
  annotations: {{demo/expires-after-hours: "{req.hours}"}}
---
apiVersion: v1
kind: ResourceQuota
metadata: {{name: cap, namespace: {name}}}
spec:
  hard: {{requests.cpu: "{4 * len(picked)}", requests.memory: {8 * len(picked)}Gi, requests.nvidia.com/gpu: "{1 if gpu else 0}"}}
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata: {{name: default-deny, namespace: {name}}}
spec:
  podSelector: {{}}
  policyTypes: [Ingress, Egress]
---
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata: {{name: {name}, namespace: argocd}}
spec:
  generators:
    - list:
        elements:
{apps}
  template:
    metadata: {{name: "{name}-{{{{scenario}}}}"}}
    spec:
      project: demos
      source: {{repoURL: https://git.example.internal/ce/scenarios.git, path: "{{{{scenario}}}}", targetRevision: stable}}
      destination: {{server: https://kubernetes.default.svc, namespace: {name}}}
      syncPolicy: {{automated: {{prune: true}}}}
# config keys these scenarios set:
#{keys.replace(chr(10), chr(10) + '#')}
"""


def resources(name: str, scenarios: list[str]) -> list[str]:
    base = [f"namespace/{name}", f"tenant-cluster/{name}", f"dns/{name}", f"oidc-client/{name}", f"licence/{name}"]
    return base + [f"workload/{name}/{s}" for s in scenarios]


@dataclass
class Fleet:
    clock: int = 0
    envs: dict = field(default_factory=dict)
    log: list = field(default_factory=list)
    spent: float = 0.0
    next_id: int = 1
    model_calls: int = 0

    def _committed(self) -> float:
        return self.spent + sum(e["hourly"] * e["hours"] for e in self.envs.values())

    def plan(self, req: Request) -> dict:
        active = sum(1 for e in self.envs.values() if slug(e["user"]) == slug(req.user))
        return plan(req, active, self._committed())

    def create(self, req: Request) -> dict:
        p = self.plan(req)
        if not p["allowed"]:
            self._note(f"refused {p['name']}: {p['findings'][0]['rule']}")
            raise EnvError(p["findings"][0]["text"])
        key = f"e{self.next_id}"
        self.next_id += 1
        self.envs[key] = {"id": key, "name": f"{p['name']}-{key}", "user": req.user, "request": asdict(req), "hourly": p["hourly"],
                          "hours": req.hours, "age": 0, "resources": resources(f"{p['name']}-{key}", p["scenarios"])}
        self._note(f"created {self.envs[key]['name']} for {req.user}, expires in {req.hours} h")
        return self.envs[key]

    def teardown(self, key: str, why: str = "deleted by user") -> None:
        e = self.envs.pop(key, None)
        if not e:
            raise EnvError("no such environment")
        self.spent = round(self.spent + e["hourly"] * e["age"], 2)
        self._note(f"{e['name']} {why}: {len(e['resources'])} resources removed, 0 left behind, cost ${e['hourly'] * e['age']:.2f}")

    def advance(self, hours: int) -> None:
        if not 1 <= hours <= 168:
            raise EnvError("advance between 1 and 168 hours")
        self.clock += hours
        for key, e in list(self.envs.items()):
            e["age"] = min(e["hours"], e["age"] + hours)
            if e["age"] >= e["hours"]:
                self.teardown(key, "expired")

    def _note(self, text: str) -> None:
        self.log.insert(0, f"hour {self.clock}: {text}")
        del self.log[40:]

    def state(self) -> dict:
        return {"clock": self.clock, "log": self.log, "budget_left": round(MONTHLY_BUDGET - SPENT_SO_FAR - self._committed(), 2),
                "envs": [{**{k: e[k] for k in ("id", "name", "user", "hourly")}, "hours_left": e["hours"] - e["age"],
                          "resources": len(e["resources"])} for e in self.envs.values()]}


class Store:
    """One isolated fleet per browser session, oldest dropped first."""

    def __init__(self, limit: int = 200):
        self.limit, self.fleets = limit, {}

    def get(self, session: str) -> Fleet:
        if session not in self.fleets:
            if len(self.fleets) >= self.limit:
                self.fleets.pop(next(iter(self.fleets)))
            self.fleets[session] = Fleet()
        return self.fleets[session]
