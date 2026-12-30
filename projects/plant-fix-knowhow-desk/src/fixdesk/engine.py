"""Word matching over fix notes, note capture, and work order import. No model."""

import csv
import io
import math
import re

from .sample import MACHINES

_STOP = {"a", "an", "and", "are", "as", "at", "be", "but", "by", "for", "from", "in", "is", "it", "its", "of", "on", "or", "so", "the", "then", "to", "was", "we", "when", "with", "after", "before", "again", "not", "no", "too"}
# Floor words that mean the same thing.
_SAME = {
    "crooked": "tilt", "tilted": "tilt", "skewed": "tilt", "slanted": "tilt",
    "lid": "cap", "closure": "cap",
    "stuck": "jam", "blocked": "jam", "jamming": "jam", "jams": "jam", "jammed": "jam",
    "short": "underfill", "underfilled": "underfill",
    "froth": "foam", "foaming": "foam",
    "wrinkle": "wrinkle", "wrinkled": "wrinkle", "creased": "wrinkle", "peeling": "lift", "lifting": "lift",
    "crushing": "crush", "crushed": "crush", "squashed": "crush",
    "loose": "loose", "torque": "torque", "picks": "pick", "dropping": "miss", "missed": "miss", "misses": "miss",
    "box": "case", "boxes": "case",
}
FIELDS = ("symptom", "cause", "fix", "check", "safety")
QUESTIONS = {
    "symptom": "What did you see or hear?",
    "cause": "What turned out to be wrong?",
    "fix": "What did you do?",
    "check": "How did you know it was fixed?",
    "safety": "What must be locked out or watched?",
}


def words(text: str) -> set[str]:
    out = set()
    for w in re.findall(r"[a-z]+", text.lower()):
        if w in _STOP or len(w) < 3:
            continue
        w = _SAME.get(w, w)
        if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]
        out.add(_SAME.get(w, w))
    return out


def search(notes: list[dict], machine: str, symptom: str) -> dict:
    asked = words(symptom)
    mine = [n for n in notes if n["machine"] == machine]
    docs = [(n, words(n["symptom"]), words(n["cause"] + " " + n["fix"])) for n in mine]
    hits = []
    for note, head, body in docs:
        score, matched = 0.0, []
        for w in asked & (head | body):
            rarity = math.log(1 + len(docs) / sum(1 for _, h, b in docs if w in h | b))
            score += rarity * (2 if w in head else 1)
            matched.append(w)
        # One shared body word is chance, not a match.
        if asked & head or len(matched) > 1:
            hits.append({**note, "score": round(score, 2), "matched": sorted(matched)})
    hits.sort(key=lambda h: (-h["score"], h["id"]))
    return {"hits": hits[:3], "searched": len(mine)}


def structure(text: str) -> dict:
    """Sorts a dictated note into fields by each sentence's cue words; what is missing is asked."""
    cues = (
        ("safety", r"lock(ed)? ?out|\bloto\b|depressur|\bbleed|\bguard|gate key|\bppe\b|\bgloves\b|eye protection|keep hands|power(ed)? off"),
        ("check", r"confirmed|verified|checked by|test(ed)?\b|ran \d+|\bpasses\b|\bheld\b|no more|good after|fixed when"),
        ("cause", r"because|caused|cause was|turned out|was worn|was broken|was loose|was clogged|was dirty|due to|found"),
        ("fix", r"replaced?|\bswapp?ed|adjust|re-?tim|tighten|clean|reset|changed?|moved?|wiped?|turned? (up|down|on)|lowered|raised"),
    )
    got: dict[str, list[str]] = {f: [] for f in FIELDS}
    for i, sentence in enumerate(s.strip() for s in re.split(r"(?<=[.!?;])\s+|\n+", text.strip()) if s.strip()):
        low = sentence.lower()
        field = next((f for f, pattern in cues if re.search(pattern, low)), "symptom" if i == 0 else "")
        if i == 0 and field != "safety":
            field = "symptom"
        got[field or "cause"].append(sentence)
    fields = {f: " ".join(v) for f, v in got.items()}
    return {"fields": fields, "missing": [{"field": f, "question": QUESTIONS[f]} for f in FIELDS if not fields[f]]}


_HEADERS = {
    "id": ("wo number", "work order", "wo", "order id", "ticket", "id"),
    "asset": ("asset name", "asset", "equipment", "machine"),
    "symptom": ("problem description", "problem", "symptom", "description", "fault"),
    "fix": ("work performed", "resolution", "action taken", "completion notes", "fix"),
    "who": ("technician", "completed by", "assigned to", "tech"),
    "date": ("closed date", "completed", "date"),
}
_ASSETS = {"filler": "fill", "capper": "capp", "labeler": "label", "packer": "pack"}


def map_columns(headers: list[str]) -> dict[str, str]:
    lower = {h.strip().lower(): h for h in headers}
    found = {}
    for field, names in _HEADERS.items():
        hit = next((lower[n] for n in names if n in lower and lower[n] not in found.values()), None)
        if hit:
            found[field] = hit
    return found


def import_orders(text: str) -> dict:
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
    columns = map_columns(list(reader.fieldnames or []))
    missing = [f for f in ("asset", "symptom", "fix") if f not in columns]
    if missing:
        return {"error": "csv: no column found for " + ", ".join(missing), "columns": columns, "notes": [], "rejected": []}
    notes, rejected = [], []
    for line, row in enumerate(reader, start=2):

        def get(f, row=row):
            return (row.get(columns.get(f, "")) or "").strip()

        machine = next((m for m, stem in _ASSETS.items() if stem in get("asset").lower()), None)
        why = "asset is not on this line: " + (get("asset") or "blank") if not machine else "no work written down" if not get("fix") else "no problem written down" if not get("symptom") else ""
        if why:
            rejected.append({"line": line, "why": why})
        else:
            notes.append({"id": "WO-" + (get("id") or str(line)), "date": get("date"), "machine": machine, "symptom": get("symptom"), "cause": "", "fix": get("fix"), "check": "", "safety": "", "who": get("who") or "not named"})
    return {"columns": columns, "notes": notes, "rejected": rejected}


def risk(notes: list[dict]) -> list[dict]:
    """Per machine: how many written fixes and how few people they come from."""
    rows = []
    for key, name in MACHINES.items():
        mine = [n for n in notes if n["machine"] == key]
        people = sorted({n["who"] for n in mine})
        top = max(people, key=lambda p: sum(n["who"] == p for n in mine), default="")
        share = round(100 * sum(n["who"] == top for n in mine) / len(mine)) if mine else 0
        level = "nothing written" if not mine else "one person" if len(people) == 1 else "leans on one" if share > 50 else "shared"
        rows.append({"machine": key, "name": name, "fixes": len(mine), "people": len(people), "top": top, "share": share, "level": level, "no_check": sum(not n["check"] for n in mine)})
    return rows
