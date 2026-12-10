"""Deploy checks, approval rules and the rollout across practices. Plain functions: no model decides anything here."""

import math
import random
import re

from .data import CHANGES, LOGS, PROPERTIES, REGIONS, SERVICES

STEPS = (5, 25, 50, 100)
MAX_ERROR_GAP = 1.0  # percentage points above the old version
MAX_LATENCY_RATIO = 1.3
MAX_RESTARTS = 2
SICK_OLD_ERRORS = 3.0  # the old version above this means the cause is outside the change
DB_CONNECTIONS = 150  # connections one service may hold
SURGE = 0.25  # extra pods during a rolling update
OPENS, CLOSES = 7, 18
HOURS = (5, 10, 16, 20)


def props(text: str) -> dict:
    lines = (ln.strip() for ln in text.splitlines())
    return {k.strip(): v.strip() for k, v in (ln.split("=", 1) for ln in lines if "=" in ln and not ln.startswith("#"))}


def _sql(text: str) -> str:
    return " ".join(re.sub(r"--[^\n]*", " ", text).upper().split())


def _pool(p: dict) -> int:
    value = p.get("spring.datasource.hikari.maximum-pool-size", "10")
    return int(value) if value.isdigit() else 10


def _pods(replicas: int) -> int:
    return replicas + math.ceil(replicas * SURGE)


def checks(facts: dict, replicas: int) -> list[dict]:
    p, sql = props(facts["properties"]), _sql(facts["sql"])
    need = _pool(p) * _pods(replicas)
    plain_secrets = [k for k, v in p.items() if re.search(r"password|secret|token|api-key", k) and v and not v.startswith("${")]
    resend = p.get("claims.resend.enabled") == "true"
    rows = [
        ("tests", "CI tests are green", facts["tests"], "Fix the failing tests."),
        ("migration", "Flyway migration works while old and new pods both run", not re.search(r"\bRENAME\b|\bDROP (COLUMN|TABLE)\b|\bALTER COLUMN \S+ (SET DATA )?TYPE\b", sql),
         "Add the new column, write to both, backfill, and drop the old one in a later release."),
        ("index", "New indexes do not lock the table during office hours", all("CONCURRENTLY" in s for s in sql.split(";") if re.search(r"CREATE (UNIQUE )?INDEX", s)),
         "Use CREATE INDEX CONCURRENTLY."),
        ("shutdown", "In-flight requests finish before a pod stops", p.get("server.shutdown") == "graceful", "Set server.shutdown=graceful."),
        ("probes", "Actuator readiness and liveness probes are on", p.get("management.endpoint.health.probes.enabled") == "true",
         "Set management.endpoint.health.probes.enabled=true."),
        ("pool", f"Connection pool fits the database during a rollout ({_pool(p)} x {_pods(replicas)} pods = {need}, limit {DB_CONNECTIONS})",
         need <= DB_CONNECTIONS, f"Set the Hikari pool to {DB_CONNECTIONS // _pods(replicas)} or less."),
        ("secrets", "Secrets come from the secret store", not plain_secrets, "Replace the value with a ${VARIABLE} filled from the secret store."),
        ("resend", "A resent claim cannot be filed twice", not resend or p.get("claims.idempotency-key") == "true", "Set claims.idempotency-key=true."),
    ]
    return [{"id": i, "label": label, "ok": bool(ok), "fix": fix} for i, label, ok, fix in rows]


def _set(text: str, key: str, value: str) -> str:
    kept = [ln for ln in text.splitlines() if ln.split("=", 1)[0].strip() != key]
    return "\n".join([*kept, f"{key}={value}"]) + "\n"


def apply_fix(facts: dict, check: str, replicas: int) -> None:
    text = facts["properties"]
    if check == "tests":
        facts["tests"] = True
    elif check == "migration":
        facts["sql"] = re.sub(r"ALTER TABLE (\w+) RENAME COLUMN \w+ TO (\w+);", r"ALTER TABLE \1 ADD COLUMN \2 integer;  -- old column stays until the next release", facts["sql"], flags=re.I)
        facts["sql"] = re.sub(r"[^;\n]*\bDROP (COLUMN|TABLE)\b[^;]*;|[^;\n]*\bALTER COLUMN\b[^;]*;", "-- moved to a later release", facts["sql"], flags=re.I)
    elif check == "index":
        facts["sql"] = re.sub(r"(CREATE (?:UNIQUE )?INDEX)(?! CONCURRENTLY)", r"\1 CONCURRENTLY", facts["sql"], flags=re.I)
    elif check == "shutdown":
        facts["properties"] = _set(text, "server.shutdown", "graceful")
    elif check == "probes":
        facts["properties"] = _set(text, "management.endpoint.health.probes.enabled", "true")
    elif check == "pool":
        facts["properties"] = _set(text, "spring.datasource.hikari.maximum-pool-size", str(DB_CONNECTIONS // _pods(replicas)))
    elif check == "secrets":
        for key in props(text):
            if re.search(r"password|secret|token|api-key", key):
                facts["properties"] = _set(facts["properties"], key, "${" + re.sub(r"\W", "_", key).upper() + "}")
    elif check == "resend":
        facts["properties"] = _set(text, "claims.idempotency-key", "true")


def gate(facts: dict, replicas: int) -> str:
    if any(not c["ok"] for c in checks(facts, replicas)):
        return "blocked"
    return "needs_approval" if facts["permissions"] else "self_serve"


def offices(hour: int) -> dict:
    """Practices open and closed at an hour of the day, Pacific time."""
    rows = [{"zone": z, "practices": n, "local_hour": (hour + ahead) % 24, "open": OPENS <= (hour + ahead) % 24 < CLOSES} for z, ahead, n in REGIONS]
    return {"zones": rows, "total": sum(r["practices"] for r in rows), "open": sum(r["practices"] for r in rows if r["open"])}


def exposed(pct: int, hour: int) -> dict:
    """Closed offices get the new version first, so open ones are reached only when no closed ones are left."""
    o = offices(hour)
    on_new = round(o["total"] * pct / 100)
    return {"practices": on_new, "open_practices": max(0, on_new - (o["total"] - o["open"]))}


def _metrics(behaviour: str, step: int, rng: random.Random) -> dict:
    def arm():
        return {"errors": round(0.2 + rng.random() * 0.15, 2), "p95": 180 + rng.randrange(0, 20), "restarts": 0}

    old, new = arm(), arm()
    if behaviour == "errors":
        new["errors"] = round(6.0 + rng.random(), 2)
    elif behaviour == "leak" and step >= 25:  # the heap takes a while to fill, so the first step looks healthy
        new["restarts"] = 4 + rng.randrange(0, 3)
        new["p95"] = 340 + rng.randrange(0, 40)
    elif behaviour == "clearinghouse_outage" and step >= 25:
        old["errors"] = round(7.0 + rng.random(), 2)
        new["errors"] = round(7.0 + rng.random(), 2)
    return {"old": old, "new": new}


def breaches(m: dict) -> list[str]:
    old, new, out = m["old"], m["new"], []
    if new["errors"] - old["errors"] > MAX_ERROR_GAP:
        out.append(f"errors {new['errors']}% on the new version against {old['errors']}% on the old")
    if new["p95"] > old["p95"] * MAX_LATENCY_RATIO:
        out.append(f"p95 latency {new['p95']} ms against {old['p95']} ms")
    if new["restarts"] > MAX_RESTARTS:
        out.append(f"{new['restarts']} pod restarts")
    return out


def rollout(change: dict, hour: int) -> dict:
    rng = random.Random(change["id"])
    steps = []

    def result(outcome, reason, action):
        return {"outcome": outcome, "steps": steps, "reason": reason, "action": action, "hour": hour,
                "logs": [] if outcome == "shipped" else LOGS.get(change["behaviour"], [])}

    for pct in STEPS:
        m = _metrics(change["behaviour"], pct, rng)
        seen = exposed(pct, hour)
        bad = breaches(m)
        if m["old"]["errors"] > SICK_OLD_ERRORS and not bad:
            steps.append({"traffic": pct, **seen, **m, "result": "pause"})
            return result("paused", f"old and new versions are failing alike ({m['old']['errors']}% and {m['new']['errors']}% errors): the cause is outside this change",
                          "Held at this step. Rolling back would not help. On-call is told.")
        steps.append({"traffic": pct, **seen, **m, "result": "rollback" if bad else "pass"})
        if bad:
            return result("rolled_back", "; ".join(bad),
                          f"Rolled back automatically at the {pct}% step. {seen['practices']} practices got the new version, "
                          f"{seen['open_practices']} of them while open.")
    return result("shipped", "every step stayed within limits", "New version serves every practice.")


def pipeline(change: dict) -> str:
    svc, replicas = change["service"], SERVICES[change["service"]]["replicas"]
    return f"""# .github/workflows/release.yml (generated)
on: {{push: {{branches: [main]}}}}
jobs:
  release:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with: {{distribution: temurin, java-version: 21}}
      - run: ./gradlew test bootBuildImage --imageName=$IMAGE
      - run: platform check --change {change['id']}
      - run: platform rollout {svc} --image $IMAGE --closed-offices-first

# deployment.yaml (generated)
apiVersion: apps/v1
kind: Deployment
metadata: {{name: {svc}}}
spec:
  replicas: {replicas}
  strategy: {{rollingUpdate: {{maxSurge: {int(SURGE * 100)}%, maxUnavailable: 0}}}}
  template:
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: app
          readinessProbe: {{httpGet: {{path: /actuator/health/readiness, port: 8080}}}}
          livenessProbe: {{httpGet: {{path: /actuator/health/liveness, port: 8080}}}}
          env: [{{name: JAVA_TOOL_OPTIONS, value: "-XX:MaxRAMPercentage=75"}}]
"""


def review(sql: str, properties: str, replicas: int) -> list[dict]:
    return checks({"tests": True, "sql": sql, "properties": properties or PROPERTIES, "permissions": []}, replicas)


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
        about = SERVICES[c["service"]]
        return {"id": cid, "title": c["title"], "author": c["author"], "service": c["service"], "about": about,
                "sql": f["sql"], "properties": f["properties"], "checks": checks(f, about["replicas"]), "gate": gate(f, about["replicas"]),
                "permissions": f["permissions"], "approved_by": self.approvals.get(cid), "rollout": self.results.get(cid), "pipeline": pipeline(c)}

    def fix(self, cid: str) -> None:
        v = self.view(cid)
        failed = [c["id"] for c in v["checks"] if not c["ok"]]
        if not failed:
            raise ShipError("nothing to fix")
        for check in failed:
            apply_fix(self.facts[cid], check, v["about"]["replicas"])
        self.audit.append(f"{cid}: author applied the suggested fix ({', '.join(failed)})")

    def approve(self, cid: str, who: str) -> None:
        v, who = self.view(cid), who.strip()
        if v["gate"] != "needs_approval":
            raise ShipError("this change does not take an approval" if v["gate"] == "self_serve" else "fix the failed checks first")
        if not who:
            raise ShipError("name the person approving", 422)
        if re.search(r"\b(ai|agent|bot)\b", who.lower().replace("-", " ")):
            self.audit.append(f"{cid}: refused approval from {who}")
            raise ShipError("an agent cannot approve new access: a person has to", 403)
        self.approvals[cid] = who
        self.audit.append(f"{cid}: {who} approved {', '.join(v['permissions'])}")

    def ship(self, cid: str, hour: int) -> None:
        v = self.view(cid)
        if v["rollout"]:
            raise ShipError("already shipped in this session")
        if v["gate"] == "blocked":
            raise ShipError("deploy checks failed: nothing was released")
        if v["gate"] == "needs_approval" and not v["approved_by"]:
            raise ShipError(f"this change asks for new access, so a person on the {v['about']['owner']} has to approve it", 403)
        self.results[cid] = rollout(CHANGES[cid], hour)
        self.audit.append(f"{cid}: {self.results[cid]['outcome'].replace('_', ' ')} ({self.results[cid]['reason']})")

    def snapshot(self) -> dict:
        queue = []
        for cid, c in CHANGES.items():
            r = self.results.get(cid)
            state = r["outcome"] if r else gate(self.facts[cid], SERVICES[c["service"]]["replicas"])
            queue.append({"id": cid, "title": c["title"], "author": c["author"], "service": c["service"], "state": state})
        return {"queue": queue, "audit": self.audit,
                "tally": {"released": len(self.results), "without_a_person": sum(1 for c in self.results if c not in self.approvals),
                          "rolled_back": sum(1 for r in self.results.values() if r["outcome"] == "rolled_back")}}
