"""The two ways in common use that the count compares against. Both are first steps that the checker keeps."""

import re

from . import reading

RISKY = ["will not shrink", "won't shrink", "never shrink", "shrink-proof", "shrink-free", "moisture-wicking", "wicking",
         "wrinkle-free", "odor-resistant", "antimicrobial", "softest", "best", "#1", "guaranteed", "than any", "!"]


def word_list(piece: dict, garment: dict, shop: dict, voice: dict) -> bool:
    """True means stopped: a forbidden word, a title over the limit, or a color title without its color."""
    text = piece["text"].lower()
    words = RISKY + voice["unwanted_words"] + shop["banned_words"]
    if any(re.search(rf"(?<!\w){re.escape(w)}" + (r"(?!\w)" if w[-1].isalnum() else ""), text) for w in words):
        return True
    if piece["field"] != "title":
        return False
    color = shop["page_color"] if shop["color_in_title"] else None
    return len(text) > shop["title_limit"] or bool(color and color.lower() not in text)


def main_entry(piece: dict, garment: dict, shop: dict, voice: dict) -> bool:
    """The word list, plus fabric, weight and origin held against the product's one main entry."""
    if word_list(piece, garment, shop, voice):
        return True
    text = piece["text"]
    main = next(iter(garment["colors"].values()))
    for _, _, claim in reading.fibers(text):
        parts = claim["parts"]
        if claim["mode"] == "exact" and any(main.get(f) != v for f, v in parts.items()):
            return True
        if claim["mode"] != "exact" and any(f not in main for f in parts):
            return True
    for m in reading.WEIGHT.finditer(text):
        if float(m[1]) != garment["weight_gsm" if m[2].lower().startswith("g") else "weight_oz"]:
            return True
    usa, imported = reading.USA.search(text), reading.IMPORTED.search(text)
    if (usa and garment["origin"] == "Imported") or (imported and garment["origin"] != "Imported"):
        return True
    return piece.get("whole_page", False) and not (usa or imported)
