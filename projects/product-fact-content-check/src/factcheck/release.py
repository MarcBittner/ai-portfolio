"""Runs the checks over the pieces, names what an approval belongs to, and counts the errors."""

import hashlib
import json
from functools import cache
from pathlib import Path

from .checks import check_picture, check_text
from .pictures import file_label
from .pictures import measure as measure_bytes

DATA = Path(__file__).parent / "data"


def load(name: str):
    return json.loads((DATA / name).read_text())


PIECES = {p["id"]: p for p in load("pieces.json")}
SHEETS = load("sheets.json")
READINGS = load("readings.json")


def limits() -> dict:
    return load("limits.json")


def picture_bytes(piece_id: str) -> bytes:
    return (DATA / "pictures" / PIECES[piece_id]["file"]).read_bytes()


@cache
def measure(piece_id: str) -> dict:
    return measure_bytes(picture_bytes(piece_id), READINGS[piece_id])


def approval_key(content: bytes, shows: dict) -> str:
    """An approval belongs to the piece (its SHA-256) and to the facts the piece shows."""
    facts = json.dumps(shows, sort_keys=True).encode()
    return hashlib.sha256(content).hexdigest() + ":" + hashlib.sha256(facts).hexdigest()


def check_piece(piece: dict, sheet: dict, data: bytes | None = None, plain: bool = False) -> dict:
    if piece["kind"] == "text":
        content = piece["text"].encode()
        out = check_text(piece["text"], READINGS[piece["id"]], sheet)
        for ref in piece["references"]:
            if not ref["right"]:
                out["verdict"] = "held"
                out["reasons"].append({"kind": "right", "text": f"No right on record: {ref['name']}."})
    else:
        content = data or picture_bytes(piece["id"])
        measured = measure_bytes(content, READINGS[piece["id"]]) if data else measure(piece["id"])
        out = check_picture(piece, READINGS[piece["id"]], measured, sheet, limits(), file_label(content), plain=plain)
    out["key"] = approval_key(content, out["shows"])
    return out


def run(sheet_id: str, plain: bool = False) -> dict:
    return {pid: check_piece(piece, SHEETS[sheet_id], plain=plain) for pid, piece in PIECES.items()}


def scores(sheet_id: str) -> dict:
    """The two errors, over the 24 pieces no limit was set on, against the judgments made by hand."""
    judged = load("judged_by_hand.json")
    fresh, plain = run(sheet_id), run(sheet_id, plain=True)
    out = {}
    for name, kind, results in (("picture", "picture", fresh), ("plain", "picture", plain), ("text", "text", fresh)):
        ids = [i for i, p in PIECES.items() if p["set"] == "measured" and p["kind"] == kind]
        pairs = [(results[i]["verdict"], judged[i][sheet_id]) for i in ids]
        out[name] = {
            "pieces": len(ids),
            "wrong_let_through": sum(got == "go" and truth == "held" for got, truth in pairs),
            "right_held": sum(got == "held" and truth == "go" for got, truth in pairs),
            "to_a_person": sum(got == "person" for got, _ in pairs),
            "unsure_let_through": sum(got == "go" and truth == "person" for got, truth in pairs),
        }
    return out
