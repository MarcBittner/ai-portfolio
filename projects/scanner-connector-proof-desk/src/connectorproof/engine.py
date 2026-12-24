"""The connector itself: turns one scanner export into ticket actions.

It needs only the Python standard library and runs by itself, so the file that was proved is the file that is handed over:

    python connector.py spec.json export.json state.json

It prints the actions as JSON, then saves what it knows about each finding in state.json.
If the actions cannot be written out, the state stays as it was and the run can be repeated.
Exit codes: 0 done, 2 a file cannot be read or written, 3 the export is older than the last one.
"""

import csv
import hashlib
import io
import json
import os
import re
import sys
from datetime import UTC, datetime

SEVERITIES = ["critical", "high", "medium", "low", "info"]
REQUIRED = ["title", "rule", "asset", "severity"]
FIELDS = [*REQUIRED, "path", "line", "detail"]
MISSING_POLICIES = ["close", "close_if_scanned", "keep"]

SECRETS = [
    ("AWS access key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})")),
    ("private key", re.compile(r"-----BEGIN [A-Z ]{0,30}PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]{0,30}PRIVATE KEY-----|\Z)")),
    ("web token", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]*")),
    ("password", re.compile(r"(?i)(?:password|passwd|secret|api_?key|token)\b['\"]?\s{0,3}[:=]\s{0,3}['\"][^'\"\s]{6,}['\"]")),
]


class BadInput(ValueError):
    """The text says what to do about it and is safe to show."""


class OldExport(BadInput):
    pass


def text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (dict, list)):
        return json.dumps(value, sort_keys=True)
    return str(value).strip()


def flatten(record: dict, prefix: str = "", depth: int = 0) -> dict[str, str]:
    """{"a": {"b": 1}} becomes {"a.b": "1"}. Of a list of objects, the first one speaks for the finding."""
    out: dict[str, str] = {}
    for name, value in record.items():
        path = f"{prefix}{name}"
        if isinstance(value, list) and value and isinstance(value[0], dict) and depth < 6:
            out.update(flatten(value[0], f"{path}.0.", depth + 1))
        elif isinstance(value, dict) and depth < 6:
            out.update(flatten(value, f"{path}.", depth + 1))
        else:
            out[path] = text(value)
    return out


def dig(doc, path: str):
    for part in path.split(".") if path else []:
        if isinstance(doc, dict) and part in doc:
            doc = doc[part]
        elif isinstance(doc, list) and part.isdecimal() and int(part) < len(doc):
            doc = doc[int(part)]
        else:
            return None
    return doc


def read_export(raw: str):
    """JSON as it is; a CSV becomes {"rows": [...]}."""
    raw = raw.lstrip("\ufeff").strip()
    if not raw:
        raise BadInput("The export is empty.")
    if raw[0] in "{[":
        try:
            doc = json.loads(raw)
        except (ValueError, RecursionError) as e:
            if isinstance(e, ValueError) and not isinstance(e, json.JSONDecodeError):
                raise BadInput("The export holds a number that is too long to read.") from None
            where = f" at line {e.lineno}" if isinstance(e, json.JSONDecodeError) else ""
            raise BadInput(f"The export is not complete JSON{where}. It may be cut off.") from None
        return {"rows": doc} if isinstance(doc, list) else doc
    try:
        rows = list(csv.DictReader(io.StringIO(raw), strict=True))
    except csv.Error as e:
        raise BadInput(f"The CSV cannot be read: {e}.") from None
    if not rows or len(rows[0]) < 2:
        raise BadInput("The export is neither JSON nor a CSV with column names.")
    return {"rows": [{(k or "extra"): v for k, v in r.items()} for r in rows]}


def records(doc, spec: dict) -> list[dict[str, str]]:
    found = dig(doc, spec["findings_at"])
    if not isinstance(found, list) or any(not isinstance(r, dict) for r in found):
        raise BadInput(f'There is no list of findings at "{spec["findings_at"]}" in this export.')
    more = unread(doc, spec["findings_at"])
    if more:
        raise BadInput(f'The export holds {more} more findings in lists beside "{spec["findings_at"]}", and they would be lost. Put all findings into one list.')
    return [flatten(r) for r in found]


def unread(doc, path: str) -> int:
    """Findings in sister lists: for runs.0.results also those of runs.1.results, and so on."""
    parts, count = path.split("."), 0
    for i, part in enumerate(parts):
        outer = dig(doc, ".".join(parts[:i]))
        if not part.isdecimal() or not isinstance(outer, list):
            continue
        for n, item in enumerate(outer):
            rows = dig(item, ".".join(parts[i + 1:])) if n != int(part) else None
            count += len(rows) if isinstance(rows, list) else 0
    return count


def scanned_targets(doc, spec: dict) -> set[str] | None:
    """The targets this run finished, or None when the export does not say."""
    cover = spec.get("coverage")
    if not cover:
        return None
    found = dig(doc, cover["at"])
    if not isinstance(found, list):
        return None
    rows = [flatten(r) if isinstance(r, dict) else {"": text(r)} for r in found]
    return {r.get(cover["name"], "") for r in rows if not cover.get("status") or r.get(cover["status"], "") in cover["done"]}


def key_of(record: dict[str, str], spec: dict) -> str:
    # Hashed before anything is masked: two different secrets would else look like one finding.
    parts = json.dumps([[f, record.get(f, "")] for f in sorted(spec["key"])])
    return hashlib.sha256(parts.encode()).hexdigest()[:20]


def secret_in(value: str) -> str | None:
    return next((name for name, rx in SECRETS if rx.search(value)), None)


def mask(value: str) -> str:
    for name, rx in SECRETS:
        value = rx.sub(f"[{name} removed]", value)
    return value


def to_finding(record: dict[str, str], spec: dict) -> tuple[dict | None, str]:
    """The finding for the platform, or None and the reason it is held."""
    out = {f: record.get(spec["fields"].get(f) or "", "") for f in FIELDS}
    for f in REQUIRED:
        if not out[f]:
            return None, f"no {f}"
    level = spec["severity_map"].get(out["severity"])
    if level not in SEVERITIES:
        return None, f'severity "{out["severity"][:30]}" has no translation'
    if not spec["key"] or not any(record.get(f) for f in spec["key"]):
        return None, "nothing to build its key from"
    out["severity"] = level
    if spec.get("mask_secrets"):
        out = {f: mask(v) for f, v in out.items()}
    return out, ""


def older(a: str, b: str) -> bool:
    """Compares moments and not letters, since the offset of a clock changes twice a year."""
    try:
        x, y = (datetime.fromisoformat(v) for v in (a, b))
        x, y = (v if v.tzinfo else v.replace(tzinfo=UTC) for v in (x, y))
        return x < y
    except ValueError:
        return a < b


def why_open(spec: dict, done: set[str] | None) -> str:
    if spec["missing"] == "keep":
        return "missing findings always stay open"
    return "the export does not say what was scanned" if done is None else "its target was not scanned"


def plan(state: dict, doc, spec: dict) -> tuple[list[dict], dict]:
    """Actions for one export and the state after it. The state that was passed in is left as it was."""
    known = {k: dict(v) for k, v in state.get("findings", {}).items()}
    when = text(dig(doc, spec["scanned_at"])) if spec.get("scanned_at") else ""
    last = state.get("last_export", "")
    if when and last and older(when, last):
        raise OldExport(f"This export is from {when}, but one from {last} is already in. It would undo newer results.")
    actions, seen, held = [], set(), set()
    for i, record in enumerate(records(doc, spec)):
        finding, why = to_finding(record, spec)
        key = key_of(record, spec) if spec["key"] else ""
        if not finding:
            actions.append({"do": "hold", "row": i, "why": why})
            # Held is not gone: an open ticket for it must not be closed.
            held.add(key)
            continue
        if key in seen:
            actions.append({"do": "merge", "row": i, "key": key})
            continue
        seen.add(key)
        old = known.get(key)
        if not old:
            actions.append({"do": "open", "row": i, "key": key, "finding": finding})
            known[key] = {"status": "open", "since": when, "asset": finding["asset"], "finding": finding}
        elif old["status"] == "closed":
            actions.append({"do": "reopen", "row": i, "key": key, "finding": finding})
            known[key] = {**old, "status": "open", "finding": finding}
        else:
            changed = old["finding"] != finding
            actions.append({"do": "update", "row": i, "key": key, "finding": finding} if changed else {"do": "same", "row": i, "key": key})
            known[key] = {**old, "finding": finding}
    done = scanned_targets(doc, spec)
    for key, old in known.items():
        if key in seen or key in held or old["status"] == "closed":
            continue
        policy = spec["missing"]
        if policy == "close" or (policy == "close_if_scanned" and done is not None and old["asset"] in done):
            actions.append({"do": "close", "key": key})
            known[key] = {**old, "status": "closed"}
        else:
            actions.append({"do": "leave open", "key": key, "why": why_open(spec, done)})
    return actions, {"findings": known, "last_export": when or last}


def check_spec(spec) -> dict:
    if not isinstance(spec, dict):
        raise BadInput("The spec must be a JSON object.")
    for name, kind in (("findings_at", str), ("fields", dict), ("severity_map", dict), ("key", list)):
        if not isinstance(spec.get(name), kind):
            raise BadInput(f'The spec has no usable "{name}".')
    if spec.get("missing") not in MISSING_POLICIES:
        raise BadInput(f'"missing" in the spec must be one of {", ".join(MISSING_POLICIES)}.')
    return spec


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    spec_file, export_file, state_file = argv
    try:
        with open(spec_file, encoding="utf-8") as f:
            spec = check_spec(json.load(f))
        with open(export_file, encoding="utf-8") as f:
            doc = read_export(f.read())
        state = {}
        if os.path.exists(state_file):
            with open(state_file, encoding="utf-8") as f:
                state = json.load(f)
        actions, after = plan(state, doc, spec)
        # Written beside the old state and swapped in last, so a crash leaves one whole file and no action unsaid.
        with open(state_file + ".new", "w", encoding="utf-8") as f:
            json.dump(after, f)
        print(json.dumps(actions, indent=1), flush=True)
        os.replace(state_file + ".new", state_file)
    except OldExport as e:
        print(e, file=sys.stderr)
        return 3
    except (ValueError, OSError) as e:
        print(e, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
