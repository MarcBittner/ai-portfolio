"""The bundled sandbox and the read-only tools an agent may call on it."""

import json
import re
from functools import cache
from pathlib import Path

from baseline import seed

SANDBOX = Path(__file__).parent / "sandbox"
ACCOUNTS = {"acct-sandbox-prod": "production cloud (Terraform, logs, backups)",
            "acct-sandbox-corp": "corporate (IdP, MDM, CI, AI agents)",
            "acct-ledger-core": "sponsor-bank ledger core (not ours to touch)"}
TF_FILES = {"acct-sandbox-prod": ["network.tf", "storage.tf", "iam.tf"],
            "acct-ledger-core": ["ledger-core.tf"]}
JSON_SOURCES = {"idp.json": seed.idp, "mdm.json": seed.mdm, "ci.json": seed.ci,
                "logging.json": seed.logging, "backups.json": seed.backups, "agents.json": seed.agents}
KEYS = {"users": "email", "devices": "device", "repos": "repo", "sources": "source",
        "alerts": "alert", "databases": "database", "agents": "agent"}

_OPEN = re.compile(r'^(\w+)((?:\s+"[^"]*")*)\s*\{$')
_ATTR = re.compile(r"^(\w+)\s*=\s*(.+)$")


def _value(raw: str):
    raw = raw.strip()
    if raw.startswith("{"):
        return dict(re.findall(r'(\w+)\s*=\s*"([^"]*)"', raw))
    if raw.startswith("["):
        return re.findall(r'"([^"]*)"', raw)
    if raw in ("true", "false"):
        return raw == "true"
    return raw.strip('"')


def parse_hcl(text: str, file: str) -> list[dict]:
    """Line-based reader for the Terraform subset used here; keeps line numbers for evidence."""
    stack: list[dict] = []
    top: list[dict] = []
    for no, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if not s:
            continue
        m = _OPEN.match(s)
        if m:
            blk = {"kind": m.group(1), "labels": re.findall(r'"([^"]*)"', m.group(2)), "file": file,
                   "line": no, "attrs": {}, "lines": {}, "children": []}
            (stack[-1]["children"] if stack else top).append(blk)
            stack.append(blk)
        elif s == "}":
            stack.pop()
        elif stack and (a := _ATTR.match(s)):
            stack[-1]["attrs"][a.group(1)] = _value(a.group(2))
            stack[-1]["lines"][a.group(1)] = no
    return top


@cache
def _tf(file: str) -> tuple[str, tuple]:
    text = (SANDBOX / file).read_text()
    return text, tuple(parse_hcl(text, file))


@cache
def _json(name: str) -> dict:
    return JSON_SOURCES[name]()


def tf_line(file: str, no: int) -> str:
    return _tf(file)[0].splitlines()[no - 1].strip()


_KEYLIKE = re.compile(r"AKIA[0-9A-Z]{16}")


def _subset(rec: dict, fields: list[str]) -> str:
    out = json.dumps({f: rec.get(f) for f in fields}, sort_keys=True, separators=(",", ":"))
    return _KEYLIKE.sub("AKIA****************", out)


def json_evidence(source: str, section: str, key_value: str, fields: list[str],
                  key: str | None = None) -> dict:
    key = key or KEYS[section]
    rec = _find(source, section, key, key_value)
    return {"source": source, "locator": f"{source}#{section}[{key}={key_value}]",
            "fields": fields, "excerpt": _subset(rec, fields)}


def absence_evidence(source: str, section: str, key: str, key_value: str) -> dict:
    try:
        _find(source, section, key, key_value)
    except KeyError:
        return {"source": source, "locator": f"{source}#{section}[{key}={key_value}]",
                "fields": [], "excerpt": ABSENT}
    raise ValueError("record exists")


def tf_evidence(file: str, no: int) -> dict:
    return {"source": file, "locator": f"{file}:L{no}", "fields": None, "excerpt": tf_line(file, no)}


def _find(source: str, section: str, key: str, key_value: str) -> dict:
    for rec in _json(source)[section]:
        if str(rec.get(key)) == key_value:
            return rec
    raise KeyError(f"{source}#{section}[{key}={key_value}]")


ABSENT = "no matching record"
_LOC = re.compile(r"^(?P<src>[^#:]+)#(?P<sec>\w+)\[(?P<key>\w+)=(?P<val>.+)\]$")


def resolve(ev: dict) -> str | None:
    """Re-read the cited place from the source files; None if it no longer exists."""
    loc = ev["locator"]
    try:
        if ev["fields"] is None:
            file, no = loc.rsplit(":L", 1)
            return tf_line(file, int(no))
        m = _LOC.match(loc)
        rec = _find(m["src"], m["sec"], m["key"], m["val"])
        return _subset(rec, ev["fields"])
    except KeyError:
        return ABSENT if ev["fields"] == [] else None
    except (IndexError, AttributeError, FileNotFoundError):
        return None


PROD, CORP, LEDGER = "acct-sandbox-prod", "acct-sandbox-corp", "acct-ledger-core"
READ_TOOLS = {
    "tf_resources": {PROD, LEDGER}, "log_config": {PROD}, "backup_status": {PROD},
    "idp_users": {CORP}, "mdm_devices": {CORP}, "ci_repos": {CORP}, "agent_registry": {CORP},
}
WRITE_TOOLS = {"apply_fix", "disable_user", "rotate_key"}


def call(tool: str, account: str, **args) -> dict:
    """Execute an already-authorised read tool. Authorisation lives in guard.py."""
    if tool == "tf_resources":
        out = []
        for f in TF_FILES.get(account, []):
            out += [b for b in _tf(f)[1] if not args.get("kind") or b["labels"][:1] == [args["kind"]]]
        return {"resources": out}
    src = {"idp_users": ("idp.json", "users"), "mdm_devices": ("mdm.json", "devices"),
           "ci_repos": ("ci.json", "repos"), "agent_registry": ("agents.json", "agents")}
    if tool in src:
        name, sec = src[tool]
        return {"records": _json(name)[sec]}
    if tool == "log_config":
        return {"sources": _json("logging.json")["sources"], "alerts": _json("logging.json")["alerts"]}
    if tool == "backup_status":
        return {"records": _json("backups.json")["databases"]}
    raise KeyError(tool)


def inventory() -> list[dict]:
    tf = [b for f in TF_FILES["acct-sandbox-prod"] for b in _tf(f)[1]]
    rows = [("Cloud resources (Terraform)", len(tf), "acct-sandbox-prod"),
            ("Users in the IdP", len(_json("idp.json")["users"]), "acct-sandbox-corp"),
            ("Managed devices", len(_json("mdm.json")["devices"]), "acct-sandbox-corp"),
            ("Source repositories", len(_json("ci.json")["repos"]), "acct-sandbox-corp"),
            ("Log sources", len(_json("logging.json")["sources"]), "acct-sandbox-prod"),
            ("Detection alerts", len(_json("logging.json")["alerts"]), "acct-sandbox-prod"),
            ("Databases with backups", len(_json("backups.json")["databases"]), "acct-sandbox-prod"),
            ("AI agents", len(_json("agents.json")["agents"]), "acct-sandbox-corp")]
    return [{"asset": a, "count": c, "account": acc} for a, c, acc in rows]
