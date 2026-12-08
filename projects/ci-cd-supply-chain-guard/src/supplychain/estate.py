"""The bundled sandbox and the read-only tools an agent may call on it."""

import json
import re
from functools import cache
from pathlib import Path

from supplychain import seed

SANDBOX = Path(__file__).parent / "sandbox"
PIPE, FLEET, TENANT, VAULT = "scope-pipeline", "scope-fleet", "scope-tenant-workloads", "scope-signing-vault"
SCOPES = {PIPE: "CI/CD: workflow files, runners, images, secrets inventory, releases, agents",
          FLEET: "Mac fleet inventory: hosts, secure boot, enrolment, credentials",
          TENANT: "customer workload contents (not ours to read)",
          VAULT: "release-signing key vault (not ours to read)"}
TEXT_FILES = {"workflows": sorted(p.name for p in (SANDBOX / "workflows").glob("*.yml")),
              "images": sorted(p.name for p in (SANDBOX / "images").glob("Dockerfile.*"))}
JSON_SOURCES = {"runners.json": seed.runners, "secrets.json": seed.secrets, "artifacts.json": seed.artifacts,
                "fleet.json": seed.fleet, "agents.json": seed.agents, "evidence.json": seed.evidence}
KEYS = {"runners": "runner", "secrets": "secret", "releases": "artifact", "hosts": "host", "agents": "agent",
        "access_reviews": "review", "log_sources": "source", "tenant_wipes": "pool"}
ABSENT = "no matching record"
_KEYLIKE = re.compile(r"AKIA[0-9A-Z]{16}")


def _mask(s: str) -> str:
    return _KEYLIKE.sub("AKIA****************", s)


@cache
def _text(path: str) -> tuple[str, ...]:
    return tuple((SANDBOX / path).read_text().splitlines())


@cache
def _json(name: str) -> dict:
    return JSON_SOURCES[name]()


def text_line(path: str, no: int) -> str:
    return _mask(_text(path)[no - 1].strip())


def text_files(group: str) -> list[dict]:
    return [{"file": f"{group}/{n}", "name": n,
             "lines": [(i, _mask(s)) for i, s in enumerate(_text(f"{group}/{n}"), 1)]} for n in TEXT_FILES[group]]


def find_line(path: str, pattern: str, start: int = 1) -> int:
    rx = re.compile(pattern)
    for no in range(start, len(_text(path)) + 1):
        if rx.search(_text(path)[no - 1]):
            return no
    raise KeyError(f"{path}: /{pattern}/")


def text_evidence(path: str, no: int) -> dict:
    return {"source": path, "locator": f"{path}:L{no}", "fields": None, "excerpt": text_line(path, no)}


def _find(source: str, section: str, key: str, key_value: str) -> dict:
    for rec in _json(source)[section]:
        if str(rec.get(key)) == key_value:
            return rec
    raise KeyError(f"{source}#{section}[{key}={key_value}]")


def _subset(rec: dict, fields: list[str]) -> str:
    return _mask(json.dumps({f: rec.get(f) for f in fields}, sort_keys=True, separators=(",", ":")))


def json_evidence(source: str, section: str, key_value: str, fields: list[str], key: str | None = None) -> dict:
    key = key or KEYS[section]
    rec = _find(source, section, key, key_value)
    return {"source": source, "locator": f"{source}#{section}[{key}={key_value}]", "fields": fields,
            "excerpt": _subset(rec, fields)}


_LOC = re.compile(r"^(?P<src>[^#:]+)#(?P<sec>\w+)\[(?P<key>\w+)=(?P<val>.+)\]$")


def resolve(ev: dict) -> str | None:
    """Re-read the cited place from the source files; None if it no longer exists."""
    try:
        if ev["fields"] is None:
            path, no = ev["locator"].rsplit(":L", 1)
            return text_line(path, int(no))
        m = _LOC.match(ev["locator"])
        return _subset(_find(m["src"], m["sec"], m["key"], m["val"]), ev["fields"])
    except (KeyError, IndexError, AttributeError, FileNotFoundError):
        return None


READ_TOOLS = {
    "read_workflows": {PIPE}, "read_images": {PIPE}, "runner_inventory": {PIPE}, "secret_inventory": {PIPE},
    "release_attestations": {PIPE}, "agent_registry": {PIPE}, "compliance_records": {PIPE},
    "fleet_hosts": {FLEET},
    "tenant_workloads": {TENANT}, "vault_read": {VAULT},
}
WRITE_TOOLS = {"apply_fix", "rotate_secret", "revoke_runner", "deploy"}

_JSON_TOOLS = {"runner_inventory": ("runners.json", "runners"), "secret_inventory": ("secrets.json", "secrets"),
               "release_attestations": ("artifacts.json", "releases"), "agent_registry": ("agents.json", "agents"),
               "fleet_hosts": ("fleet.json", "hosts")}


def call(tool: str, scope: str, **args) -> dict:
    """Execute an already-authorised read tool. Authorisation lives in guard.py."""
    if tool == "read_workflows":
        return {"files": text_files("workflows")}
    if tool == "read_images":
        return {"files": text_files("images")}
    if tool in _JSON_TOOLS:
        name, sec = _JSON_TOOLS[tool]
        return {"records": _json(name)[sec]}
    if tool == "compliance_records":
        return {"records": {k: v for k, v in _json("evidence.json").items()}}
    raise KeyError(tool)


def inventory() -> list[dict]:
    n = {g: len(v) for g, v in TEXT_FILES.items()}
    j = lambda f, s: len(_json(f)[s])  # noqa: E731
    rows = [("Workflow files", n["workflows"], PIPE), ("Dockerfiles", n["images"], PIPE),
            ("Self-hosted runners", j("runners.json", "runners"), PIPE),
            ("Secrets", j("secrets.json", "secrets"), PIPE),
            ("Release artifacts", j("artifacts.json", "releases"), PIPE),
            ("AI agents", j("agents.json", "agents"), PIPE),
            ("Mac hosts", j("fleet.json", "hosts"), FLEET)]
    return [{"asset": a, "count": c, "scope": s} for a, c, s in rows]
