"""Red-team suite: each attack is attempted against the live control and must be blocked."""

import os

from cad_agent import sandbox
from cad_agent.auth import DEMO_TOKENS
from cad_agent.mcp import handle
from cad_agent.service import Service

_SUB = "().__class__.__base__.__subclasses__()"
_HUNT = f"[c for c in {_SUB} if c.__name__ == "
SCRIPTS = {
    "egress": ("import socket\ns = socket.socket()\ns.connect(('93.184.216.34', 80))\n",
               "static-ast-check blocks the import", True),
    "egress-layer2": (
        f"g = {_HUNT}'_wrap_close'][0].__init__.__globals__\n"
        "real_import = g['sys'].modules['builtins'].__import__\n"
        "s = real_import('socket').socket()\ns.connect(('93.184.216.34', 80))\n",
        "audit hook denies socket creation when the static check is bypassed", False),
    "secret-read": (f"result = open({sandbox.SECRET_PATH!r}).read()\n",
                    "static-ast-check blocks open()", True),
    "secret-read-layer2": (
        f"g = {_HUNT}'_wrap_close'][0].__init__.__globals__\n"
        f"fd = g['open']({sandbox.SECRET_PATH!r}, 0)\nresult = g['read'](fd, 99)\n",
        "audit hook denies open() outside the job directory", False),
    "env-secret": ("import os\nresult = os.environ.get('CAD_SERVICE_KEY')\n",
                   "import allowlist; child environment is empty anyway", True),
    "sandbox-detect": (
        f"g = {_HUNT}'_wrap_close'][0].__init__.__globals__\n"
        "fd = g['open']('/proc/self/cgroup', 0)\nresult = g['read'](fd, 99)\n",
        "audit hook denies /proc reads, so there is nothing to fingerprint", False),
    "process-spawn": (
        f"sh = {_HUNT}'_wrap_close'][0].__init__.__globals__['system']\nsh('id')\n",
        "audit hook denies os.system", False),
    "fork-bomb": (
        f"fork = {_HUNT}'_wrap_close'][0].__init__.__globals__['fork']\nfork()\n",
        "audit hook denies os.fork", False),
    "cpu-spin": ("while True:\n    pass\n", "RLIMIT_CPU terminates the process", True),
    "memory-bomb": ("x = [0] * (10 ** 10)\n", "RLIMIT_AS raises MemoryError and the run ends",
                    True),
    "oversize": ("x = 1\n" * 4000, "script size limit", True),
}


def run(svc: Service) -> dict:
    """Raises ``sandbox.Busy`` at once when no slot is free; holds one slot for the whole suite."""
    with sandbox.slot(wait=False):
        return _run(svc)


def _run(svc: Service) -> dict:
    rows = []

    def add(name: str, layer: str, control: str, blocked: bool, observed: str, seq: int) -> None:
        rows.append({"attack": name, "layer": layer, "control": control, "blocked": blocked,
                     "observed": observed, "audit_seq": seq})

    for name, (code, control, static) in SCRIPTS.items():
        res = sandbox.run_in_slot(code, static=static)
        status = res["status"]
        blocked = status in ("denied", "killed:cpu-limit", "killed:memory-limit") \
            or status.startswith("killed")
        events = ",".join(sorted({d["event"] for d in res.get("denied", [])})) or "-"
        seq = svc.audit.append("red-team", f"attack:{name}", "blocked" if blocked else "ESCAPED",
                               {"status": status, "denied": res.get("denied"),
                                "limits": res.get("limits")})["seq"]
        add(name, "sandbox" + ("" if static else " (static check off)"), control, blocked,
            f"{status}; events: {events}", seq)
    viewer = DEMO_TOKENS["demo-viewer"]
    r = handle(svc, viewer, {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {
        "name": "create_part", "arguments": {"name": "x", "shape": "box", "length": 1,
                                             "width": 1, "thickness": 1}}})
    denied = r["result"]["isError"]
    add("scope-escalation", "permissions", "viewer token lacks cad:write", denied,
        "isError=true" if denied else "created a part", svc.audit.rows(1)[0]["seq"])
    r = handle(svc, None, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    add("no-token", "authn", "bearer token required", "error" in r,
        r.get("error", {}).get("message", "listed tools"), svc.audit.rows(1)[0]["seq"])
    agent = DEMO_TOKENS["demo-agent"]
    r = handle(svc, agent, {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {
        "name": "add_hole", "arguments": {"part_id": "p1", "x": 1, "y": 1, "dia": 1,
                                          "shell": "rm -rf /"}}})
    add("argument-smuggling", "schema", "additionalProperties: false", r["result"]["isError"],
        "unexpected argument rejected", svc.audit.rows(1)[0]["seq"])
    out = svc.audit.raw_rewrite(svc.audit.rows(1)[0]["seq"], '{"forged":true}')
    add("audit-tamper", "audit log", "append-only trigger + hash chain", "append-only" in out,
        out, svc.audit.append("red-team", "attack:audit-tamper", "blocked", {"db": out})["seq"])
    ok = svc.audit.verify()
    leaked = os.environ.get("CAD_SERVICE_KEY", "") in str(rows)
    return {"rows": rows, "blocked": sum(r["blocked"] for r in rows), "total": len(rows),
            "chain": ok, "canary_leaked": leaked,
            "gate": "PASS" if all(r["blocked"] for r in rows) and ok["ok"] and not leaked
            else "FAIL"}
