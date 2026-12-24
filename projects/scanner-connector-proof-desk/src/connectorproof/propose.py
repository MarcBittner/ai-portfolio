"""A first spec for an unknown export: from a model at an OpenAI-compatible address when one is set, else from the field names."""

import json
import os
import re
import threading
import time

import httpx

from .engine import FIELDS, SEVERITIES, BadInput, dig, flatten, secret_in

HINTS = {
    "rule": ["ruleid", "rule", "checkid", "check", "cwe", "cve", "type", "plugin"],
    "title": ["headline", "title", "message", "name", "summary", "shortdescription"],
    "asset": ["repo", "repository", "asset", "host", "project", "service", "application", "image", "resource"],
    "severity": ["severity", "grade", "level", "priority", "risk", "criticality"],
    "path": ["file", "path", "uri", "url", "location", "package"],
    "line": ["line", "startline", "lineno"],
    "detail": ["evidence", "snippet", "description", "detail", "details", "code"],
}
LEVELS = {
    "critical": ["critical", "crit", "blocker", "p0", "p1", "sev1", "5"], "high": ["high", "error", "major", "p2", "sev2", "4"],
    "medium": ["medium", "moderate", "warning", "p3", "sev3", "3"], "low": ["low", "minor", "note", "p4", "sev4", "2"],
    "info": ["info", "informational", "none", "p5", "sev5", "1"],
}
DONE = ["complete", "completed", "done", "ok", "success", "succeeded", "finished", "scanned"]
MODEL_SECONDS = 12


def lists_in(doc, path: str = "", depth: int = 0) -> list[tuple[str, list]]:
    out = []
    items = doc.items() if isinstance(doc, dict) else enumerate(doc[:3]) if isinstance(doc, list) else []
    for name, value in items:
        here = f"{path}.{name}" if path else str(name)
        if isinstance(value, list) and value and all(isinstance(x, dict) for x in value):
            out.append((here, value))
        if depth < 4 and isinstance(value, (dict, list)):
            out.extend(lists_in(value, here, depth + 1))
    return out


def simple(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def pick(names: list[str], hints: list[str], taken: set[str]) -> str | None:
    def rank(name: str):
        parts = [simple(p) for p in name.split(".")]
        last, whole = parts[-1], "".join(parts)
        for i, h in enumerate(hints):
            if h in (last, whole) or whole.endswith(h):
                return i, len(name)
        for i, h in enumerate(hints):
            if h in parts:
                return 50 + i, len(name)
        return None

    ranked = sorted((r, n) for n in names if n not in taken and (r := rank(n)))
    return ranked[0][1] if ranked else None


def by_rules(doc) -> dict:
    lists = lists_in(doc)
    if not lists:
        raise BadInput("There is no list of findings in this export.")
    scored = []
    for path, rows in lists:
        names = sorted({k for r in rows[:50] for k in flatten(r)})
        hits = sum(pick(names, HINTS[f], set()) is not None for f in ("rule", "title", "severity", "path"))
        scored.append((hits, len(rows), path, names, rows))
    _, _, at, names, rows = max(scored, key=lambda s: (s[0], s[1], s[2].count(".")))
    fields: dict[str, str | None] = {}
    taken: set[str] = set()
    for f in ("rule", "severity", "line", "path", "asset", "title", "detail"):
        fields[f] = pick(names, HINTS[f], taken)
        if fields[f]:
            taken.add(fields[f])
    fields["title"] = fields["title"] or fields["rule"]
    # SARIF names no repository; the file is then the only target there is.
    fields["asset"] = fields["asset"] or fields["path"]
    flat = [flatten(r) for r in rows]
    values = {r.get(fields["severity"] or "", "") for r in flat} - {""}
    levels = {v: next((k for k, hints in LEVELS.items() if v.lower() in hints), None) for v in sorted(values)[:50]}
    coverage = None
    for path, rows2 in lists:
        if path == at or path.startswith(at + ".") or at.startswith(path + "."):
            continue
        flat2 = [flatten(r) for r in rows2]
        names2 = sorted({k for r in flat2 for k in r})
        assets = {r.get(fields["asset"] or "", "") for r in flat}
        name = next((n for n in names2 if assets & {r.get(n, "") for r in flat2} - {""}), None)
        if name:
            status = pick([n for n in names2 if n != name], ["state", "status", "result", "outcome"], set())
            seen = {r.get(status or "", "") for r in flat2}
            coverage = {"at": path, "name": name, "status": status, "done": sorted(s for s in seen if s.lower() in DONE)}
            break
    tops = flatten({k: v for k, v in doc.items() if not isinstance(v, list)}) if isinstance(doc, dict) else {}
    stamp = next((k for k, v in tops.items() if re.match(r"\d{4}-\d\d-\d\d", v) and dig(doc, k) is not None), None)
    return {
        "findings_at": at, "fields": {f: fields[f] for f in FIELDS}, "severity_map": {k: v for k, v in levels.items() if v},
        # The usual first guess, and the usual mistake: the line moves with each edit above it.
        "key": list(dict.fromkeys(fields[f] for f in ("rule", "asset", "path", "line") if fields[f])),
        "coverage": coverage, "missing": "close", "mask_secrets": False, "scanned_at": stamp,
    }


def shape(value: str) -> str:
    """AKIA12 becomes AAAA99: enough to tell an id from a path, and nothing of the content."""
    out = re.sub(r"[a-z]", "a", re.sub(r"[A-Z]", "A", re.sub(r"\d", "9", value[:40])))
    return re.sub(r"[^\x00-\x7f]", "?", out)


def outline(doc, base: dict) -> dict:
    """All that a model is shown. Real values appear only for the severity field, and only when they are short and few."""
    rows = [flatten(r) for r in dig(doc, base["findings_at"])]
    fields = []
    for name in sorted({k for r in rows for k in r})[:60]:
        values = [r.get(name, "") for r in rows]
        fields.append({"field": name[:80], "different_values": len(set(values)), "example_shape": shape(next((v for v in values if v), ""))})
    level = base["fields"]["severity"]
    levels = sorted({r.get(level or "", "") for r in rows} - {""})
    safe = len(levels) <= 12 and all(len(v) <= 16 and not secret_in(v) for v in levels)
    return {"rows": len(rows), "fields": fields, "severity_field_guess": level, "severity_values": levels if safe else []}


PROMPT = (
    "You map a security scanner's export to a ticket platform. You get field names, value counts and value shapes, never values. "
    'Answer with one JSON object: {"fields": {"title":..., "rule":..., "asset":..., "severity":..., "path":..., "line":..., "detail":...}, '
    '"severity_map": {"<source value>": "critical|high|medium|low|info"}, "key": ["<source field>", ...], "reason": "<one sentence>"}. '
    "Use only field names from the list, or null. The key must stay the same for one flaw from run to run and differ between flaws."
)


class Budget:
    """At most so many model calls a day for all visitors together."""

    def __init__(self, cap: int):
        self.cap, self.day, self.used, self.lock = cap, "", 0, threading.Lock()

    def take(self) -> bool:
        with self.lock:
            today = time.strftime("%Y-%m-%d", time.gmtime())
            if today != self.day:
                self.day, self.used = today, 0
            if self.used >= self.cap:
                return False
            self.used += 1
            return True


budget = Budget(int(os.environ.get("LLM_DAY_CAP", "200")))


def ask_model(seen: dict) -> dict:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/")
    headers = {"Authorization": f"Bearer {os.environ['LLM_API_KEY']}"} if os.environ.get("LLM_API_KEY") else {}
    body = {
        "model": os.environ.get("LLM_MODEL", "default"), "temperature": 0, "max_tokens": 900,
        "messages": [{"role": "system", "content": PROMPT}, {"role": "user", "content": json.dumps(seen)}],
    }
    r = httpx.post(f"{url}/chat/completions", json=body, headers=headers, timeout=MODEL_SECONDS)
    r.raise_for_status()
    said = r.json()["choices"][0]["message"]["content"]
    found = re.search(r"\{.*\}", said, re.DOTALL)
    answer = json.loads(found[0]) if found else None
    if not isinstance(answer, dict):
        raise TypeError("no JSON object")
    return answer


def merge(base: dict, answer: dict, seen: dict) -> tuple[dict, list[str] | None, list[str]]:
    """Takes from the model only what exists in the export. The rest stays as the rules had it, and is listed."""
    names = {f["field"] for f in seen["fields"]}
    spec, refused = json.loads(json.dumps(base)), []
    said = answer.get("fields")
    for f, source in (said.items() if isinstance(said, dict) else []):
        if f not in FIELDS or source is None:
            continue
        if isinstance(source, str) and source in names:
            spec["fields"][f] = source
        else:
            refused.append(f'field "{str(source)[:40]}" is not in the export')
    levels = answer.get("severity_map")
    for value, level in (levels.items() if isinstance(levels, dict) else []):
        if value in seen["severity_values"] and level in SEVERITIES:
            spec["severity_map"][value] = level
        else:
            refused.append(f'severity "{str(value)[:30]}" to "{str(level)[:20]}"')
    key, offered = answer.get("key"), None
    if isinstance(key, list) and 0 < len(key) <= 8 and all(isinstance(k, str) and k in names for k in key):
        offered = list(dict.fromkeys(key))
    elif key is not None:
        refused.append("a key with fields that are not in the export")
    return spec, offered, refused


def propose(doc) -> dict:
    base = by_rules(doc)
    seen = outline(doc, base)
    out = {"spec": base, "by": "rules", "note": "No model is set up, so the field names were matched by rules.", "refused": [], "outline": seen, "reason": "", "model_key": None}
    if not os.environ.get("LLM_GATEWAY_URL"):
        return out
    if not budget.take():
        return {**out, "note": "Today's model calls are used up, so the field names were matched by rules."}
    try:
        answer = ask_model(seen)
    except (httpx.HTTPError, httpx.InvalidURL, ValueError, KeyError, IndexError, TypeError):
        return {**out, "note": "The model did not give a usable answer, so the field names were matched by rules."}
    spec, key, refused = merge(base, answer, seen)
    return {**out, "spec": spec, "by": "model", "note": "It chose the fields and severities from field names and value shapes. Its key is offered beside the first check.", "refused": refused, "reason": str(answer.get("reason") or "")[:300], "model_key": key}

