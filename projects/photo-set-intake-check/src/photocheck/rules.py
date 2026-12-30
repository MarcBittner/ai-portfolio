"""The intake rules for one face-photo set. Pure functions over measurements; no image is ever received."""
from __future__ import annotations

from datetime import date

CATEGORIES = {"recent": {"label": "Selfies taken today", "min": 2, "max": 4},
              "pose": {"label": "Head-turn selfies", "min": 2, "max": 4},
              "history": {"label": "Older selfies from your gallery", "min": 3, "max": 16}}
ANGLES = ("up", "down", "left", "right")
MIN_TOTAL, MAX_TOTAL = 7, 24
YEARS_BACK, MIN_GAP_DAYS = 10, 365
MIN_SIDE, DARK, BRIGHT, MIN_SHARPNESS, SAME_PHOTO_BITS = 720, 50, 215, 60.0, 5
RATE_CENTS, BONUS_PERCENT = 50, 40


def years_before(day: date, years: int) -> date:
    try:
        return day.replace(year=day.year - years)
    except ValueError:
        return day.replace(year=day.year - years, day=28)


def faults(p: dict, today: date) -> list[str]:
    out = []
    taken = p.get("taken_on")
    if min(p["width"], p["height"]) < MIN_SIDE:
        out.append(f"Too small: the short side needs {MIN_SIDE} pixels.")
    if p["brightness"] < DARK:
        out.append("Too dark. Face a window or a lamp.")
    if p["brightness"] > BRIGHT:
        out.append("Too bright. Step out of direct light.")
    if p["sharpness"] < MIN_SHARPNESS:
        out.append("Blurred. Hold the phone still and clean the lens.")
    if taken is None:
        out.append("No date. Enter the day it was taken.")
    elif taken > today:
        out.append("The date is in the future.")
    elif p["category"] in ("recent", "pose") and taken != today:
        out.append("Must be taken today.")
    elif p["category"] == "history" and taken < years_before(today, YEARS_BACK):
        out.append(f"Older than {YEARS_BACK} years.")
    elif p["category"] == "history" and taken == today:
        out.append("Dated today, so it is not an older photo.")
    if p["category"] == "pose" and p.get("angle") not in ANGLES:
        out.append("Say which way the head is turned.")
    return out


def same_photo(a: str, b: str) -> bool:
    return bin(int(a, 16) ^ int(b, 16)).count("1") <= SAME_PHOTO_BITS


def check(photos: list[dict], today: date, bonus: bool = False) -> dict:
    results, kept, counts, angles = [], [], dict.fromkeys(CATEGORIES, 0), set()
    for p in photos:
        why = faults(p, today)
        twin = next((k for k in kept if same_photo(p["hash"], k["hash"])), None)
        if twin:
            why.append(f"Looks the same as {twin['name']}.")
        if not why and p["category"] == "pose" and p["angle"] in angles:
            why.append(f"There is already a photo turned {p['angle']}.")
        if not why and (counts[p["category"]] >= CATEGORIES[p["category"]]["max"] or len(kept) >= MAX_TOTAL):
            why.append("Over the limit for this group.")
        if not why:
            kept.append(p)
            counts[p["category"]] += 1
            if p["category"] == "pose":
                angles.add(p["angle"])
        results.append({"name": p["name"], "category": p["category"], "accepted": not why, "why": why})

    older = sorted(p["taken_on"] for p in kept if p["category"] == "history")
    span = (older[-1] - older[0]).days if older else 0
    todo = [f"Add {c['min'] - counts[k]} more to '{c['label']}'." for k, c in CATEGORIES.items() if counts[k] < c["min"]]
    if len(kept) < MIN_TOTAL:
        todo.append(f"Add {MIN_TOTAL - len(kept)} more usable photos in any group.")
    if len(older) >= 2 and span < MIN_GAP_DAYS:
        todo.append("The oldest and newest older selfies must be at least one year apart.")
    ready = not todo
    base = len(kept) * RATE_CENTS
    extra = base * BONUS_PERCENT // 100 if bonus else 0
    return {"ready": ready, "accepted": len(kept), "rejected": len(results) - len(kept), "counts": counts, "span_days": span,
            "todo": todo, "photos": results, "pay_cents": base + extra if ready else 0, "pay_if_complete_cents": base + extra}
