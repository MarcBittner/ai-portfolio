"""Turn a branch and a requester into an environment plan. Every number and decision is made here."""

from __future__ import annotations

import hashlib
import math
import re
from dataclasses import asdict, dataclass, replace

# name: (path prefix, services it calls, USD per hour on small Fargate tasks, seconds to boot)
SERVICES: dict[str, tuple[str, tuple[str, ...], float, int]] = {
    "web": ("services/web/", ("api",), 0.025, 70),
    "api": ("services/api/", ("pricing", "vault", "lending", "search"), 0.049, 90),
    "pricing": ("services/pricing/", (), 0.099, 150),
    "vault": ("services/vault/", (), 0.025, 60),
    "lending": ("services/lending/", (), 0.049, 80),
    "search": ("services/search/", (), 0.025, 60),
}
DB_HOURLY = 0.16          # one small Aurora instance on a copy-on-write clone
SEED_DB_HOURLY = 0.08
SEARCH_HOURLY = 0.12      # single-node search domain with a sampled index
BASE_HOURLY = 0.012       # queues, bucket prefix, load balancer rule
STAGING_COPY_HOURLY = round(sum(s[2] for s in SERVICES.values()) * 2 + 1.16 + 0.48 + 0.08, 3)
BUDGET_USD = 25.0
TTL_CAP = {"engineer": 72, "agent": 4}
DATA = ("masked-clone", "seed", "raw-clone")


class PlanError(ValueError):
    pass


@dataclass(frozen=True)
class Request:
    branch: str
    files: tuple[str, ...]
    requester: str = "engineer"
    hours: int = 8
    data: str = "masked-clone"

    def check(self) -> Request:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,60}", self.branch):
            raise PlanError("branch name: letters, digits, . _ / - only, up to 61 characters")
        if self.requester not in TTL_CAP:
            raise PlanError("requester must be engineer or agent")
        if self.data not in DATA:
            raise PlanError(f"data must be one of {', '.join(DATA)}")
        if not 1 <= self.hours <= 720:
            raise PlanError("hours must be between 1 and 720")
        if not self.files or len(self.files) > 100 or any(len(f) > 200 for f in self.files):
            raise PlanError("give 1 to 100 changed file paths")
        return self


def env_id(branch: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", branch.lower()).strip("-")[:24].strip("-")
    return f"{slug}-{hashlib.sha256(branch.encode()).hexdigest()[:4]}"


def changed_services(files: tuple[str, ...]) -> list[str]:
    return [n for n, s in SERVICES.items() if any(f.startswith(s[0]) for f in files)]


def callers(name: str) -> set[str]:
    out: set[str] = set()
    for other, s in SERVICES.items():
        if name in s[1]:
            out |= {other} | callers(other)
    return out


def plan(req: Request) -> dict:
    req.check()
    changed = changed_services(req.files)
    migration = any(f.startswith("db/migrations/") for f in req.files)
    shared_code = any(f.startswith("libs/") for f in req.files)
    if shared_code:
        changed = list(SERVICES)
    # A changed service is only reachable by a test request if everything that calls it is branch-local too.
    own = set(changed)
    for name in changed:
        own |= callers(name)
    if not own:
        own = {"web", "api"}
    own_list = [n for n in SERVICES if n in own]
    shared = [n for n in SERVICES if n not in own]
    eid = env_id(req.branch)
    own_search = "search" in changed
    seeded = req.data == "seed"

    services = [{"name": n, "mode": "branch copy",
                 "why": "changed in this branch" if n in changed else "calls a changed service",
                 "hourly": SERVICES[n][2]} for n in own_list]
    services += [{"name": n, "mode": "shared staging", "why": "unchanged: routed to staging", "hourly": 0.0} for n in shared]

    db_secs = 240 if seeded else 540
    steps = [{"name": "Route", "detail": f"https://{eid}.preview.example.test sends x-env: {eid}; unknown services fall back to staging",
              "start": 0, "seconds": 40}]
    steps.append({"name": "Database", "detail": ("empty Aurora instance, schema plus seed set" if seeded else
                                                  "Aurora copy-on-write clone: no data is copied until written"),
                  "start": 0, "seconds": db_secs})
    t = db_secs
    if req.data == "masked-clone":
        steps.append({"name": "Mask", "detail": "emails, names, addresses and bank fields rewritten before any service can connect",
                      "start": t, "seconds": 180})
        t += 180
    if migration:
        steps.append({"name": "Migrate", "detail": "run this branch's migrations on its own database only", "start": t, "seconds": 45})
        t += 45
    steps.append({"name": "Seed", "detail": "test accounts, 200 cards, one open loan, one vaulted item", "start": t, "seconds": 30})
    t += 30
    boot = max(SERVICES[n][3] for n in own_list)
    steps.append({"name": "Services", "detail": f"deploy {', '.join(own_list)} as ECS services tagged env={eid}",
                  "start": t, "seconds": boot})
    ready = t + boot
    if own_search:
        steps.append({"name": "Search index", "detail": "own single-node index built from a 5,000 item sample",
                      "start": t, "seconds": 420})
        ready = max(ready, t + 420)
    steps.append({"name": "Smoke test", "detail": "sign in, price a card, list the vault, search, quote a loan",
                  "start": ready, "seconds": 60})
    ready += 60

    resources = [f"alb-rule/{eid}", f"sqs/{eid}-jobs", f"s3-prefix/{eid}/"]
    resources.append(f"rds/{eid}-db")
    resources += [f"ecs-service/{eid}-{n}" for n in own_list]
    if own_search:
        resources.append(f"search-domain/{eid}")
    secrets = ["branch database password (expires with the environment)", "sandbox payment key"]

    lines = [("Services", math.fsum(SERVICES[n][2] for n in own_list)),
             ("Database", SEED_DB_HOURLY if seeded else DB_HOURLY),
             ("Routing, queues, storage", BASE_HOURLY)]
    if own_search:
        lines.append(("Search", SEARCH_HOURLY))
    hourly = math.fsum(v for _, v in lines)
    total = round(hourly * req.hours, 2)

    findings = []
    if req.data == "raw-clone":
        findings.append({"rule": "RAW-DATA", "text": "Unmasked production data may not leave production.",
                         "fix": "use a masked clone"})
    cap = TTL_CAP[req.requester]
    if req.hours > cap:
        who = "An AI agent" if req.requester == "agent" else "An engineer"
        findings.append({"rule": "TTL-CAP", "text": f"{who} may hold an environment for {cap} hours at most; asked for {req.hours}.",
                         "fix": f"tear down after {cap} hours (renewable by a person)"})
    if total > BUDGET_USD:
        fits = max(1, int(BUDGET_USD / hourly))
        findings.append({"rule": "BUDGET", "text": f"${total:.2f} is over the ${BUDGET_USD:.0f} limit per environment.",
                         "fix": f"tear down after {min(fits, cap)} hours"})
    guards = ["no route to production: network and IAM role are scoped to this environment's tag",
              "outbound payments and email go to sandboxes", "teardown is scheduled before anything is created"]
    if req.requester == "agent":
        guards.append("agent gets a short-lived role that can read its own logs and database, and cannot change IAM or Terraform")

    return {"id": eid, "request": {**asdict(req), "files": list(req.files)},
            "url": f"https://{eid}.preview.example.test", "services": services, "migration": migration,
            "steps": steps, "ready_seconds": ready, "teardown_after_hours": req.hours,
            "teardown_seconds": 360 if own_search else 240, "resources": resources, "secrets": secrets, "guards": guards,
            "cost": {"hourly": round(hourly, 3), "total": total,
                     "lines": [{"name": n, "hourly": round(v, 3)} for n, v in lines],
                     "full_copy_total": round(STAGING_COPY_HOURLY * req.hours, 2)},
            "findings": findings, "allowed": not findings}


def safe_request(req: Request) -> Request:
    """The closest request that passes every guardrail."""
    data = "masked-clone" if req.data == "raw-clone" else req.data
    out = replace(req, data=data, hours=min(req.hours, TTL_CAP[req.requester]))
    while out.hours > 1 and plan(out)["cost"]["total"] > BUDGET_USD:
        out = replace(out, hours=out.hours - 1)
    return out
