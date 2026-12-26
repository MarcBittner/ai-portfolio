"""The invented letters and the first draft of the instruction sheet."""
import copy
import csv
import io
import json
from collections import defaultdict
from datetime import date
from pathlib import Path

SETS = {"practice": "practice", "held-a": "held", "held-b": "reserve"}
_LETTERS = [{**x, "set": SETS[x["set"]]}
            for x in json.loads((Path(__file__).parent / "letters.json").read_text(encoding="utf-8"))]
_SHEET = {
    "definitions": {
        "error": "The borrower says we did something wrong on the loan, even if they never use the word error.",
        "info": "The borrower asks in writing for facts or papers about their loan.",
        "hardship": "The borrower cannot make the payment, or soon will not be able to, and wants help.",
        "general": "Nothing is claimed, asked or at risk. Address changes, payment forms, thanks.",
    },
    "cues": {
        "error": ["notice of error", "error", "mistake", "incorrect"],
        "info": ["request for information", "please send me", "request a copy"],
        "hardship": ["hardship", "loan modification", "lost my job"],
        "general": ["new address", "change of address", "autopay", "extra principal", "insurance", "thank you"],
    },
    "unmatched_to_person": False,
    "two_routes_to_person": False,
}
INPUTS = {"volume": 2400, "share_error": 4, "share_info": 5, "share_hardship": 3, "read_min": 6, "confirm_min": 2,
          "reroute_min": 10, "rate": 42, "miss_cost": 250, "running": 1200, "sample_pct": 10, "tolerance_pct": 5}

TRUTHS = {"error": "error", "notice of error": "error", "payoff": "error", "info": "info",
          "request for information": "info", "owner": "info", "hardship": "hardship", "general": "general",
          "ordinary": "general", "ordinary mail": "general"}


def sample_letters() -> list[dict]:
    return copy.deepcopy(_LETTERS)


def first_sheet() -> dict:
    return copy.deepcopy(_SHEET)


def parse_letters(text: str, limit: int, held_only: bool) -> tuple[list[dict], list[str]]:
    """Labelled letters from pasted CSV. Every other letter of a type is held back unless `held_only`."""
    rows = csv.DictReader(io.StringIO(text.strip().lstrip("\ufeff"), newline=""), skipinitialspace=True)
    names = {(n or "").strip().lower() for n in rows.fieldnames or []}
    lacking = [n for n in ("id", "type", "text") if n not in names]
    if lacking:
        raise ValueError(f"The first line must name the columns id, type and text. Missing: {', '.join(lacking)}.")
    out, problems, seen, per_type = [], [], set(), defaultdict(int)
    for n, raw in enumerate(rows, 1):
        row = {(k or "").strip().lower(): (v or "").strip() for k, v in raw.items() if isinstance(v, str) or v is None}
        i, kind, body = row.get("id", ""), row.get("type", "").lower(), row.get("text", "")
        received = row.get("received") or date.today().isoformat()
        why = ""
        if not i or len(i) > 40:
            why = "needs an id of 1 to 40 characters"
        elif i in seen:
            why = f"repeats the id {i}"
        elif kind not in TRUTHS:
            why = f'has the type "{kind[:30]}"; use error, payoff, info, owner, hardship or general'
        elif not body or len(body) > 3000:
            why = "needs a text of 1 to 3,000 characters"
        else:
            try:
                received = date.fromisoformat(received).isoformat()
                if not "2000" < received < "2100":
                    raise ValueError
            except ValueError:
                why = f'has the date "{received[:20]}"; use the form 2026-03-02'
        if why:
            problems.append(f"Letter {n} {why}.")
            continue
        seen.add(i)
        truth = TRUTHS[kind]
        per_type[truth] += 1
        words = row.get("words", "")[:80]
        out.append({"id": i, "set": "held" if held_only or per_type[truth] % 2 == 0 else "practice", "text": body,
                    "received": received, "truth": truth, "why": "", "words": words if words.lower() in body.lower() else "",
                    "clock": "" if truth == "general" else kind if kind in ("payoff", "owner") else truth})
        if len(out) > limit:
            raise ValueError(f"At most {limit} letters at a time.")
    return out, problems
