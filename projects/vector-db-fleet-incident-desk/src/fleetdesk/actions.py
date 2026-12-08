"""Trust gate: only allow-listed read, rollback and capacity verbs may be proposed or approved; every decision is audited."""
import re
import threading
import time

ALLOW = (
    re.compile(r"^kubectl (--context \S+ )?(-n \S+ )?(get|describe|logs|rollout (status|undo|restart))\b"),
    re.compile(r"^kubectl (--context \S+ )?(-n \S+ )?scale (deploy|statefulset)/[\w.-]+ --replicas=[1-9]\d*$"),
    re.compile(r"^helm (--kube-context \S+ )?(-n \S+ )?(history|status|rollback) [\w.-]+( \d+)?$"),
    re.compile(r"^argocd app (sync|diff|get) [\w.-]+$"),
    re.compile(r"^terraform (plan|apply) \S.*$"),
    re.compile(r"^etcdctl (--endpoints=\S+ )?(endpoint status|alarm list|defrag|alarm disarm|compact \d+)( -w \w+)?$"),
)
NEEDS_SECOND = re.compile(r"^(terraform apply|etcdctl .*\b(defrag|alarm disarm|compact)\b|kubectl .*\bscale\b)")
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


def dry_run(command: str, approver2: str) -> dict:
    ok, why = check(command)
    if not ok:
        return {"status": "blocked", "detail": why}
    if NEEDS_SECOND.match(command.strip()) and not approver2.strip():
        return {"status": "needs_second_approver", "detail": "etcd defrag, scaling and infrastructure apply need a named second approver"}
    return {"status": "dry_run_ok", "detail": f"simulated only, nothing executed: {command}"}
