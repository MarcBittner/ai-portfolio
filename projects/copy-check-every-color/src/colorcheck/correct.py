"""Corrections are built from the fact sheet, never by a model, and are checked again by the caller."""

import re

from .reach import SMALL


def composition(fibers: dict) -> str:
    named = sorted(((f, v) for f, v in fibers.items() if v >= SMALL), key=lambda x: -x[1])
    text = [f"{v}% {f}" for f, v in named]
    small = sum(v for v in fibers.values() if v < SMALL)
    if small:
        text.append(f"{small}% other fiber")
    return ", ".join(text)


def join(names: list[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def fabric_line(garment: dict, colors: list[str]) -> str:
    groups: dict[str, list[str]] = {}
    for color in colors:
        groups.setdefault(composition(garment["colors"][color]), []).append(color)
    if len(groups) == 1:
        return f"{next(iter(groups))}."
    solids = [c for c in colors if c not in garment.get("heathers", [])]
    return " ".join(f"{'Solid colors' if names == solids and len(names) > 1 else join(names)}: {mix}."
                    for mix, names in groups.items())


def weight_line(garment: dict) -> str:
    return f"{garment['weight_oz']} oz ({garment['weight_gsm']} gsm) fabric."


def shrink_line(garment: dict) -> str:
    first = "Preshrunk. " if garment.get("preshrunk") else ""
    return (f"{first}May shrink up to {garment['shrink_length_pct']}% in length "
            f"and {garment['shrink_width_pct']}% in width.")


def origin_line(garment: dict) -> str:
    return garment["origin"].rstrip(".") + "."


def tidy(title: str) -> str:
    title = re.sub(r"\s+", " ", title)
    title = re.sub(r"\s+,", ",", title)
    title = re.sub(r",(\s*,)+", ",", title)
    title = re.sub(r"\s+(in|with|and|of)\s*(?=,|$)", "", title, flags=re.IGNORECASE)
    return title.strip(" ,-")


def shorten(title: str, limit: int, keep: str | None) -> str | None:
    """Drop whole comma parts from the end; the part naming the color of the page stays."""
    parts = title.split(", ")
    i = len(parts) - 1
    while len(", ".join(parts)) > limit and i > 0:
        if not keep or keep.lower() not in parts[i].lower():
            del parts[i]
        i -= 1
    short = ", ".join(parts)
    return short if len(short) <= limit else None
