"""Token-walk execution of the generated graph; connector jobs call the legacy simulator under a config."""
import copy
import re

from bpmndesk import legacy
from bpmndesk.bpmn import Graph

DEFAULT_CONFIG = {"timeout_ms": 2000, "retries": 0, "date_format": "%y%m%d", "soft_error_check": False, "token_refresh": False}
GOOD_DATE = "%Y%m%d"


class ConnectorError(Exception):
    def __init__(self, kind: str, message: str):
        super().__init__(message)
        self.kind = kind


def default_config() -> dict:
    c = copy.deepcopy(DEFAULT_CONFIG)
    c["date_format"] = GOOD_DATE
    return c


def run_job(job: str, case: dict, cfg: dict, fault: str, log: list) -> dict:
    op = "pay" if job.rsplit(":", 1)[-1] in ("pay", "post", "update", "record") else "get"
    attempts = cfg["retries"] + 1
    for attempt in range(1, attempts + 1):
        token_ok = cfg["token_refresh"]
        r = legacy.call(op, case["policy_id"], fault, attempt, token_ok)
        log.append(f"[{job}] attempt {attempt}/{attempts} -> HTTP {r.status} in {r.latency_ms} ms body={r.body[:60]!r}")
        if r.latency_ms > cfg["timeout_ms"]:
            log.append(f"[{job}] ERROR read timeout after {cfg['timeout_ms']} ms")
            if attempt == attempts:
                raise ConnectorError("timeout_no_retry", f"timeout after {cfg['timeout_ms']} ms")
            continue
        if r.status == 401:
            log.append(f"[{job}] ERROR 401 UNAUTHORIZED, no token refresh configured")
            raise ConnectorError("auth_expired", "401 from legacy system")
        if r.status == 200 and re.match(r"^ERR\d+", r.body):
            if cfg["soft_error_check"] and attempt < attempts:
                log.append(f"[{job}] WARN soft error in 200 body, retrying")
                continue
            log.append(f"[{job}] ERROR body starts with {r.body[:5]!r}; connector treated it as data")
            if not cfg["soft_error_check"]:
                log.append(f"[{job}] ERROR cannot parse fixed-width record: unexpected layout")
            raise ConnectorError("soft_error_200", "legacy error returned inside HTTP 200")
        if op == "get":
            try:
                return legacy.parse_record(r.body, cfg["date_format"])
            except ValueError as e:
                log.append(f"[{job}] ERROR ValueError: {e}")
                raise ConnectorError("schema_mismatch", str(e)) from e
        return {"paid": True}
    raise ConnectorError("unknown", "exhausted")


def evaluate(cond: str, case: dict) -> bool:
    m = re.match(r"^=\s*([a-z0-9_]+)\s*(>=|<=|>|<)\s*([\d.]+)$", cond)
    if not m or m.group(1) not in case:
        raise ConnectorError("condition", f"cannot evaluate {cond!r} on case variables {sorted(case)}")
    a, b = float(case[m.group(1)]), float(m.group(3))
    return {">": a > b, "<": a < b, ">=": a >= b, "<=": a <= b}[m.group(2)]


def run(g: Graph, case: dict, cfg: dict, fault: str) -> dict:
    log, trail, cur, ctx = [], [], "start", dict(case)
    out = {i: [f for f in g.flows if f[1] == i] for i in g.nodes}
    status, failed = "completed", None
    for _ in range(60):
        n = g.nodes[cur]
        trail.append(cur)
        if n["kind"] == "end":
            break
        try:
            if n["kind"] in ("service", "agent") and n["job"].startswith("legacy:"):
                ctx.update(run_job(n["job"], ctx, cfg, fault, log))
                log.append(f"[{n['id']}] completed {n['name']}")
            elif n["kind"] == "user":
                log.append(f"[{n['id']}] user task created: {n['name']} (auto-approved by the simulation)")
            elif n["kind"] in ("service", "agent"):
                log.append(f"[{n['id']}] {n['job']} done (simulated)")
            if n["kind"] == "xor":
                nxt = next((f for f in out[cur] if f[3] and evaluate(f[3], ctx)), None) or next(f for f in out[cur] if not f[3])
                log.append(f"[{n['id']}] gateway took '{nxt[4]}'")
            else:
                nxt = out[cur][0]
        except ConnectorError as e:
            status, failed = "incident", {"element": n["id"], "kind_hint": e.kind}
            log.append(f"[{n['id']}] INCIDENT raised on {n['name']!r}: {e}")
            break
        cur = nxt[2]
    return {"status": status, "trail": trail, "log": log, "failed_element": failed and failed["element"], "context": ctx}
