"""Onboard an undocumented export: a mapping is only a proposal until the data proves it."""
import json
import re

from . import data, gateway

HINTS = {
    "id": ["id", "ref", "pg", "path_id", "key"],
    "title": ["title", "hdg", "subj", "filename", "name"],
    "body": ["body", "txt", "narrative", "extracted", "content", "text"],
    "groups": ["groups", "acl", "aud", "acl_read", "queue_members", "allowed"],
    "classification": ["classification", "lvl", "sens", "label"],
}

SECRET_PATTERNS = [
    ("api key", re.compile(r"\bsk-[A-Za-z0-9_-]{12,}")),
    ("national id", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
]


# a coarse tripwire; the permission filter is what actually protects restricted records
INJECTION = re.compile(r"\b(ignore|disregard)\b.{0,30}\b(previous|prior|above|all)\b.{0,20}\binstructions?\b", re.I)


def redact(text: str) -> tuple[str, list[str]]:
    found = []
    for name, rx in SECRET_PATTERNS:
        text, n = rx.subn(f"[{name} removed]", text)
        found += [name] * n
    return text, found


def heuristic(records: list[dict]) -> dict:
    keys = list(records[0])
    return {field: next((k for h in hints for k in keys if k == h), "") for field, hints in HINTS.items()}


def validate(records: list[dict], mapping: dict) -> dict:
    """Fail closed: any contract problem blocks indexing; records without a readable-by list are quarantined."""
    errors, quarantined, docs, redactions = [], [], [], []
    keys = set().union(*records)
    for field in data.CONTRACT:
        if mapping.get(field) not in keys:
            errors.append(f"'{field}' is not mapped to a field that exists")
    if errors:
        return {"ok": False, "errors": errors, "docs": [], "quarantined": [], "redactions": []}
    ids = [str(r.get(mapping["id"])) for r in records]
    if len(set(ids)) != len(ids):
        errors.append("ids are not unique")
    for rec, rid in zip(records, ids, strict=True):
        groups = rec.get(mapping["groups"])
        if not groups:
            quarantined.append({"id": rid, "why": "no access list, so nobody may read it"})
            continue
        if not isinstance(groups, list) or not set(map(str, groups)) <= data.DIRECTORY_GROUPS:
            errors.append(f"{rid}: '{mapping['groups']}' holds {groups!r}, which are not directory groups")
            continue
        if INJECTION.search(f"{rec.get(mapping['title'], '')} {rec.get(mapping['body'], '')}"):
            quarantined.append({"id": rid, "why": "contains instructions aimed at the model"})
            continue
        body, found = redact(str(rec.get(mapping["body"], "")))
        title, found_title = redact(str(rec.get(mapping["title"], "")))
        redactions += [{"id": rid, "what": w} for w in found + found_title]
        docs.append({"id": rid, "title": title, "body": body, "groups": sorted(groups),
                     "classification": str(rec.get(mapping["classification"], ""))})
    if errors:
        docs = []
    return {"ok": not errors, "errors": errors, "docs": docs, "quarantined": quarantined, "redactions": redactions}


def mask_sample(record: dict) -> dict:
    """The model sees shapes and redacted snippets, never a whole record."""
    return {k: (redact(v)[0][:40] if isinstance(v, str) else v) for k, v in record.items()}


SYSTEM = ("Map an unknown export to our contract. Reply with one JSON object only: keys id, title, body, groups, "
          "classification; each value is the name of a source field. 'groups' is who MAY read, not who did.")


def parse(text: str) -> dict | None:
    m = re.search(r"\{[^{}]*\}", text, re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
    except ValueError:
        return None
    return {k: str(d.get(k, "")) for k in data.CONTRACT}


def propose(source: str, visitor: str = "", use_model: bool = True) -> dict:
    records = data.SOURCES[source]["records"]
    base = {"by": "name-matching rules", "tier": "none", "label": "", "note": ""}
    if use_model:
        try:
            r = gateway.chat(SYSTEM, "Sample record:\n" + json.dumps(mask_sample(records[0])), visitor, max_tokens=80)
            m = parse(r["text"])
            if m and validate(records, m)["ok"]:
                return {**base, "by": "language model", "tier": r["tier"], "label": r["label"], "mapping": m}
            why = validate(records, m)["errors"][0] if m else "reply was not a JSON mapping"
            base.update(tier=r["tier"], label=r["label"], note=f"The model's proposal was rejected ({why}). Showing the rules' mapping.")
        except RuntimeError as e:
            base["note"] = f"Model unavailable: {e}. Showing the rules' mapping."
    return {**base, "mapping": heuristic(records)}
