"""What differs between two plans, and between the two versions of the Terraform."""
import difflib
import json

from golive import engine

LIMIT = 400


def leaves(after, unknown, path=""):
    """Every attribute of a planned resource as {path: text}. Unknown ones say so."""
    if unknown is True:
        return {path: "(known after apply)"}
    if isinstance(after, dict) or (after is None and isinstance(unknown, dict)):
        out = {}
        unknown = unknown if isinstance(unknown, dict) else {}
        for key in sorted(set(after or {}) | set(unknown)):
            out.update(leaves((after or {}).get(key), unknown.get(key), f"{path}.{key}" if path else key))
        return out
    if isinstance(after, list):
        out = {}
        unknown = unknown if isinstance(unknown, list) else []
        for i, item in enumerate(after):
            out.update(leaves(item, unknown[i] if i < len(unknown) else None, f"{path}[{i}]"))
        return out
    return {} if after is None else {path: after if isinstance(after, str) else json.dumps(after)}


def resources(plan):
    return {c["address"]: leaves(c["change"]["after"], c["change"]["after_unknown"])
            for c in plan["resource_changes"] if c["mode"] == "managed" and c["change"]["actions"] != ["delete"]}


def statements_only(old, new):
    """For two access policies, keep the statements that differ instead of the whole text."""
    try:
        a, b = json.loads(old)["Statement"], json.loads(new)["Statement"]
    except (ValueError, KeyError, TypeError):
        return old, new
    a, b = ([s] if isinstance(s, dict) else s for s in (a, b))

    def only(these, others):
        return "; ".join(json.dumps(s, separators=(",", ":")) for s in these if s not in others) or None

    return only(a, b), only(b, a)


def short(text):
    return text if text is None or len(text) <= LIMIT else text[:LIMIT] + " ..."


def plan_lines(before, after):
    old, new = resources(before), resources(after)
    lines = []
    for address in sorted(set(old) | set(new)):
        if address not in old or address not in new:
            lines.append({"address": address, "attribute": "(whole resource)",
                          "old": "planned" if address in old else None, "new": "planned" if address in new else None})
            continue
        a, b = old[address], new[address]
        for key in sorted(set(a) | set(b)):
            if a.get(key) != b.get(key):
                was, now = statements_only(a.get(key), b.get(key))
                lines.append({"address": address, "attribute": key, "old": short(was), "new": short(now)})
    return lines


def terraform_diff(service_id, folder):
    base = engine.ROOT / "services" / service_id
    out = []
    for path in sorted((base / folder).rglob("*.tf")):
        name = path.relative_to(base / folder).as_posix()
        old, new = (base / name).read_text().splitlines(), path.read_text().splitlines()
        # Drop the two file-name lines; the first @@ line says where the change is.
        diff = list(difflib.unified_diff(old, new, lineterm="", n=2))[2:]
        if diff:
            out.append({"file": name, "lines": diff})
    return out
