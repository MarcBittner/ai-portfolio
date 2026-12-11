"""Trust gate: only allow-listed read/rollback verbs may be proposed or approved; every decision is audited."""
import re
import threading
import time

ALLOW = (
    re.compile(r"^kubectl (-n \S+ )?(get|describe|logs|rollout (status|undo|restart))\b"),
    re.compile(r"^kubectl get pods\b"),
    re.compile(r"^git revert [0-9a-fA-F]{7,40}( --no-edit)?$"),
    re.compile(r"^flux (reconcile (kustomization|helmrelease)|get (kustomizations|helmreleases)) [\w.-]+( --with-source)?$"),
    re.compile(r"^terraform (plan|apply) \S.*$"),
)
DENY = re.compile(
    r"(?<![\w-])(delete|destroy|drain|cordon)(?![\w-])|--force|--grace-period=0|rm\s+-|--replicas=0|[;&|`$<>]"
)


def check(command: str) -> tuple[bool, str]:
    cmd = command.strip()
    if not cmd or len(cmd) > 200:
        return False, "empty or too long"
    if DENY.search(cmd):
        return False, "contains a destructive verb or shell metacharacter"
    if not any(rx.match(cmd) for rx in ALLOW):
        return False, "not on the allow-list"
    return True, "allowed"


class Audit:
    def __init__(self, cap: int = 200):
        self._rows: list[dict] = []
        self._lock = threading.Lock()
        self._cap = cap

    def add(self, row: dict) -> dict:
        row = {**row, "at": time.strftime("%H:%M:%S", time.gmtime())}
        with self._lock:
            self._rows.append(row)
            del self._rows[: -self._cap]
        return row

    def rows(self) -> list[dict]:
        with self._lock:
            return list(reversed(self._rows))


def dry_run(command: str, second_approver: bool, approver2: str) -> dict:
    ok, why = check(command)
    if not ok:
        return {"status": "blocked", "detail": why}
    if second_approver and not approver2.strip():
        return {"status": "needs_second_approver", "detail": "infrastructure apply needs a named second approver"}
    return {"status": "dry_run_ok", "detail": f"simulated only, nothing executed: {command}"}
