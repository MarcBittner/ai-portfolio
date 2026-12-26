"""Runs the test notes, whose right asset is known, against each proposed change, and says which change may go out."""

import json
import math
from pathlib import Path

from .network import Network
from .shapes import Fix, Reading, Settings
from .solver import decide, nearest_pin

DATA = Path(__file__).parent / "data"
CHANGES = [
    ("now", "In use now", "", {}),
    ("words", "Let the words overrule the phone", "Fewer questions when a crew writes from the truck or the yard.",
     {"words_first": True}),
    ("runner", "Skip the runner-up check", "Set the pin as soon as one asset fits, however close the next one is.",
     {"gap": 0}),
    ("tight", "Trust a spoken distance to 10%", "A tighter circle leaves fewer assets to choose from.",
     {"distance_pct": 10}),
    ("wide", "Allow 40% on a spoken distance", "Crews guess distances. Fewer notes clash with themselves.",
     {"distance_pct": 40}),
]


def notes(name: str) -> list[dict]:
    return json.loads((DATA / f"{name}.json").read_text())


def most_wrong(clean: int) -> float:
    """After `clean` pins without a mistake, the true share of wrong pins is below this with 95% confidence."""
    return 1 - 0.05 ** (1 / clean) if clean else 1.0


def clean_needed(share: float) -> int:
    return math.ceil(math.log(0.05) / math.log(1 - share))


def verdict(right: int, wrong: int, asked: int, target_pct: float, ask_limit_pct: float, asked_now: int | None = None) -> tuple[str, str]:
    total = right + wrong + asked
    share = 100 * asked / total
    if wrong:
        pins = "1 pin lands" if wrong == 1 else f"{wrong} pins land"
        return "Hold", f"{pins} on the wrong asset."
    if share > ask_limit_pct:
        return "Hold", f"{share:.0f}% of notes come back as a question. Your limit is {ask_limit_pct:.0f}%."
    if asked_now is not None and asked >= asked_now:
        return "No gain", f"No wrong pin, but {asked} questions instead of {asked_now}." if asked > asked_now else (
            f"No wrong pin, and the same {asked} questions as now.")
    bound = 100 * most_wrong(right)
    if bound > target_pct:
        need = clean_needed(target_pct / 100)
        return "Ship, with a person checking each pin", (
            f"No wrong pin in {right}, but so few still allow up to {bound:.0f}% wrong. "
            f"{need} clean pins would show it is under {target_pct:g}%.")
    return "Ship", f"No wrong pin in {right}, so fewer than {target_pct:g}% are wrong, with 95% confidence."


def run(net: Network, cases: list[tuple[dict, Reading]], settings: Settings) -> list[dict]:
    out = []
    for note, reading in cases:
        fix = Fix(**note["fix"]) if note["fix"] else None
        got = decide(net, reading, fix, settings)
        result = "asked" if not got["asset"] else "right" if got["asset"] == note["meant"] else "wrong"
        out.append({"id": note["id"], "result": result, "asset": got["asset"]})
    return out


def compare(net: Network, cases: list[tuple[dict, Reading]], now: Settings, own: Settings | None, target_pct: float,
            ask_limit_pct: float) -> dict:
    rows = []
    plans = [(k, name, why, now.model_copy(update=change)) for k, name, why, change in CHANGES]
    if own:
        plans.append(("own", "Your own settings", "", own))
    for key, name, why, settings in plans:
        results = run(net, cases, settings)
        n = {r: sum(x["result"] == r for x in results) for r in ("right", "wrong", "asked")}
        says, reason = verdict(n["right"], n["wrong"], n["asked"], target_pct, ask_limit_pct,
                               rows[0]["asked"] if rows else None)
        if key == "now":
            says = says.replace("Ship", "Keep")
        rows.append({"key": key, "name": name, "why": why, "settings": settings.model_dump(), **n, "verdict": says,
                     "reason": reason, "results": results})
    pins = [nearest_pin(net, Fix(**n["fix"]) if n["fix"] else None,
                        next((c.word for c in r.clauses if c.kind == "type"), None)) for n, r in cases]
    with_phone = [(p, n) for p, (n, _) in zip(pins, cases, strict=True) if p]
    return {"rows": rows, "total": len(cases), "nearest": {
        "with_phone": len(with_phone), "wrong": sum(net.ids[p[0]] != n["meant"] for p, n in with_phone)}}
