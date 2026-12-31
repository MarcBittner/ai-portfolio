"""Routing, linguist approval and the evaluation that gates a reader change."""
from . import checks, data


class BadRequest(ValueError):
    def __init__(self, field: str, message: str):
        super().__init__(message)
        self.field = field


def settings(threshold, off) -> tuple:
    if isinstance(threshold, bool) or not isinstance(threshold, (int, float)) or not 0 <= threshold <= 1:
        raise BadRequest("threshold", "threshold must be a number from 0 to 1")
    if not isinstance(off, (list, tuple)) or any(o not in checks.CHECKS for o in off):
        raise BadRequest("off", f"off must list check names from: {', '.join(checks.CHECKS)}")
    return float(threshold), tuple(off)


def known(reader: str) -> str:
    if reader not in data.READERS:
        raise BadRequest("reader", f"reader must be one of: {', '.join(data.READERS)}")
    return reader


def look(doc: dict, reader: str, threshold: float, off: tuple) -> dict:
    fields = []
    for f in doc["fields"]:
        r = data.reading(doc, f, reader)
        flags = checks.run(f["kind"], doc["lang"], r["read"], r["out"], doc["intake_name"], off)
        low = r["conf"] < threshold
        fields.append({**{k: f[k] for k in ("key", "label", "label_src", "kind", "src")}, **r, "flags": flags, "low": low, "review": bool(flags) or low})
    waiting = sum(x["review"] for x in fields)
    return {**{k: doc[k] for k in ("id", "title", "lang", "scan", "intake_name")}, "fields": fields, "waiting": waiting,
            "route": "Reviewer queue" if waiting else "Straight to linguist"}


def queue(reader: str, threshold: float, off: tuple) -> list:
    return [look(d, reader, threshold, off) for d in data.DOCS]


def approve(doc_id: str, reader: str, threshold: float, off: tuple, edits: dict, confirms: dict, linguist: str) -> dict:
    doc = next((d for d in data.DOCS if d["id"] == doc_id), None)
    if doc is None:
        raise BadRequest("doc", "no such document")
    for name, value in (("edits", edits), ("confirms", confirms)):
        if not isinstance(value, dict) or any(not isinstance(v, str) or len(v) > 200 for v in value.values()):
            raise BadRequest(name, f"{name} must map field names to text of at most 200 characters")
    if not isinstance(linguist, str) or len(linguist) > 60:
        raise BadRequest("linguist", "linguist must be text of at most 60 characters")
    view = look(doc, reader, threshold, off)
    blocking, lines, record = [], [], []
    for f in view["fields"]:
        key = f["key"]
        edit, reason = edits.get(key, "").strip(), confirms.get(key, "").strip()
        final = edit or f["out"]
        changed = final != f["out"]
        # a correction is checked against the page as the reviewer sees it, not against the reader's misreading
        after = checks.run(f["kind"], doc["lang"], f["src"], final, doc["intake_name"], off) if changed else f["flags"]
        if changed and after and not reason:
            blocking.append({"field": key, "why": f"{f['label']}: your correction still fails “{after[0]['label']}”. {after[0]['why']}"})
        elif not changed and f["review"] and not reason:
            why = f["flags"][0]["why"] if f["flags"] else f"Confidence {f['conf']:.0%} is under your limit."
            blocking.append({"field": key, "why": f"{f['label']}: correct it, or say why it is right. {why}"})
        lines.append(f"{f['label']}: {final}")
        if changed or reason:
            record.append({"doc": doc_id, "field": key, "model": f["out"], "final": final, "reason": reason})
    if not linguist.strip():
        blocking.append({"field": "linguist", "why": "A qualified linguist must put their name to every document."})
    out = {"approved": not blocking, "blocking": blocking, "record": record}
    if not blocking:
        head = f"{doc['title']} — translated from {doc['lang']}"
        out["document"] = "\n".join([head, "", *lines, "", f"Approved by: {linguist.strip()}", "Demonstration text from made-up data."])
    return out


def distance(a: str, b: str) -> int:
    row = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        prev, row[0] = row[0], i
        for j, cb in enumerate(b, 1):
            prev, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, prev + (ca != cb))
    return row[-1]


def score(reader: str, threshold: float, off: tuple) -> dict:
    s = {"reader": reader, "name": data.READERS[reader]["name"], "fields": 0, "wrong": 0, "caught_by_check": 0, "caught_by_confidence": 0,
         "escaped": [], "to_review": 0, "false_alarms": 0, "edit_characters": 0}
    for doc, view in zip(data.DOCS, queue(reader, threshold, off), strict=True):
        for truth, got in zip(doc["fields"], view["fields"], strict=True):
            wrong = got["out"] != truth["out"]
            s["fields"] += 1
            s["to_review"] += got["review"]
            s["false_alarms"] += bool(got["flags"]) and not wrong
            if wrong:
                s["wrong"] += 1
                s["edit_characters"] += distance(got["out"], truth["out"])
                if got["flags"]:
                    s["caught_by_check"] += 1
                elif got["low"]:
                    s["caught_by_confidence"] += 1
                else:
                    s["escaped"].append({"doc": doc["title"], "field": truth["label"], "got": got["out"], "should": truth["out"]})
    return s


def evaluate(threshold: float, off: tuple) -> dict:
    current, candidate = score("current", threshold, off), score("candidate", threshold, off)
    reasons = []
    if candidate["escaped"]:
        reasons.append(f"{len(candidate['escaped'])} wrong field would reach the linguist unmarked. The limit is none.")
    if candidate["wrong"] > current["wrong"]:
        reasons.append("It gets more fields wrong than the reader in use.")
    return {"current": current, "candidate": candidate, "release": not reasons, "reasons": reasons}
