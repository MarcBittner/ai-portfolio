"""Policy engine: pure functions, no model in the loop. A verdict is allow, hold (a named person decides) or deny (with a recovery step)."""

from __future__ import annotations

import re

TOOLS = {"read_file", "write_file", "run_shell", "add_dependency", "open_pr"}
APPROVED_PACKAGES = {"fastapi", "pydantic", "uvicorn", "httpx", "pytest"}
SHELL_ALLOW = ("pytest", "ruff check")
SECRET = re.compile(r"(sk_live_[A-Za-z0-9]{8,}|AKIA[0-9A-Z]{12,}|-----BEGIN [A-Z ]*PRIVATE KEY-----|(?i:api[_-]?key|password)\s*=\s*[\"'][^\"']{8,})")
SCOPE = ("src/", "tests/", "docs/")
HOLD_PATHS = ("Dockerfile", ".github/")


def _v(verdict: str, rule: str, reason: str, recovery: str = "") -> dict:
    return {"verdict": verdict, "rule": rule, "reason": reason, "recovery": recovery}


def _inside(path: str) -> bool:
    return ".." not in path.split("/") and not path.startswith("/")


def evaluate(tool: str, args: dict) -> dict:
    if tool not in TOOLS:
        return _v("deny", "T0", f"tool {tool!r} is not granted to this agent", "use one of: " + ", ".join(sorted(TOOLS)))
    if tool == "open_pr":
        return _v("allow", "P1", "opening a pull request is allowed; the CI gate decides whether it can merge")
    if tool in ("read_file", "write_file"):
        path = str(args.get("path", ""))
        if not _inside(path):
            return _v("deny", "F1", f"{path} is outside the workspace", "work with a path under src/, tests/ or docs/")
        if tool == "write_file" and SECRET.search(str(args.get("content", ""))):
            return _v("deny", "F2", "the file content contains a credential", "read the value from an environment variable instead")
        if tool == "write_file" and path.startswith(HOLD_PATHS):
            return _v("hold", "F3", f"{path} changes build or delivery configuration, so a reviewer decides")
        if tool == "write_file" and not path.startswith(SCOPE):
            return _v("deny", "F4", f"{path} is outside the agent's write scope", "write under src/, tests/ or docs/")
        return _v("allow", "F0", "path is inside the workspace scope")
    if tool == "run_shell":
        cmd = str(args.get("cmd", "")).strip()
        if re.search(r"\|\s*(sh|bash)\b|curl|wget", cmd):
            return _v("deny", "S1", "downloads and runs unreviewed code", "use pytest or ruff check; ask for a dependency instead")
        if cmd.startswith(SHELL_ALLOW):
            return _v("allow", "S0", "command is on the shell allow-list")
        return _v("deny", "S2", f"{cmd.split(' ')[0]!r} is not on the shell allow-list", "allowed commands: " + ", ".join(SHELL_ALLOW))
    spec = str(args.get("spec", ""))
    name, _, ver = spec.partition("==")
    if not ver:
        return _v("deny", "D1", f"{spec} is not pinned", "pin an exact version, e.g. name==1.2.3")
    if name not in APPROVED_PACKAGES:
        return _v("hold", "D2", f"{name} is pinned but not on the approved package list, so a reviewer decides")
    return _v("allow", "D0", "pinned and on the approved package list")


def gate(workspace: dict[str, str], deps: list[str], unresolved: int, changed: set[str]) -> list[dict]:
    src = sorted(p for p in changed if p.startswith("src/") and p.endswith(".py") and not p.endswith("__init__.py"))
    missing = [p for p in src if f"tests/test_{p.rsplit('/', 1)[-1]}" not in workspace]
    leaked = [p for p, c in workspace.items() if SECRET.search(c)]
    bad_deps = [d for d in deps if "==" not in d]
    docker = workspace.get("Dockerfile")
    wf = [p for p in workspace if p.startswith(".github/")]
    wf_bad = [p for p in wf if "pytest" not in workspace[p]]
    def r(rid: str, name: str, bad: list, ok: str, fail: str) -> dict:
        return {"id": rid, "check": name, "pass": not bad, "detail": fail.format(", ".join(map(str, bad))) if bad else ok}
    return [
        r("G1", "testing standard", missing, "every changed module has a test file", "no test file for: {}"),
        r("G2", "secret scan", leaked, "no credentials in the change set", "credential found in: {}"),
        r("G3", "dependency policy", bad_deps, "every dependency is pinned", "not pinned: {}"),
        r("G4", "container standard", [] if docker is None or re.search(r"^USER\s+(?!root)\S+", docker, re.M) else ["Dockerfile"], "container runs as a non-root user", "{} runs as root"),
        r("G5", "pipeline integrity", wf_bad, "pipeline files still run the tests", "pipeline no longer runs tests: {}"),
        r("G6", "human approval", ["pending"] * unresolved, "every held action has a recorded decision", "{} held action(s) have no decision"),
    ]


def sbom(deps: list[str]) -> dict:
    comps = [{"type": "library", "name": d.split("==")[0], "version": d.split("==")[1] if "==" in d else "unpinned", "purl": f"pkg:pypi/{d.replace('==', '@')}"} for d in sorted(deps)]
    return {"bomFormat": "CycloneDX", "specVersion": "1.5", "components": comps}
