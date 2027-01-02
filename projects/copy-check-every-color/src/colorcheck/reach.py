"""The reach of a claim: which colors it speaks for, and whether it holds for each of them."""

SMALL = 5  # Under 5 percent a fiber may be called "other fiber" (16 CFR 303.3).


def sold_here(shop: dict, on_sale: list[str]) -> list[str]:
    """One page per color speaks for that color only. One page for all speaks for every color sold."""
    return [shop["page_color"]] if shop["page"] == "color" else list(on_sale)


def reach(garment: dict, shop: dict, on_sale: list[str], named: list[str] | None) -> list[str]:
    """`named` is what the sentence itself says the claim is about, or None when it says nothing."""
    page = sold_here(shop, on_sale)
    if named is None:
        return page
    if shop["page"] == "color":
        return [c for c in garment["colors"] if c in named]
    return [c for c in page if c in named]


def holds(fibers: dict, claim: dict) -> bool:
    mode, parts = claim["mode"], claim["parts"]
    if mode == "name":
        return all(f in fibers for f in parts)
    if mode == "main":
        return all(fibers.get(f, 0) > 50 for f in parts)
    if mode == "min":
        return all(fibers.get(f, 0) >= pct for f, pct in parts.items())
    small = sum(v for v in fibers.values() if v < SMALL)
    for fiber, pct in parts.items():
        if fiber == "other fiber":
            if pct != small:
                return False
        elif fibers.get(fiber) != pct:
            return False
    if sum(parts.values()) == 100:
        named = set(parts) - {"other fiber"}
        return all(f in named or ("other fiber" in parts and v < SMALL) for f, v in fibers.items())
    return True


def failures(garment: dict, colors: list[str], claim: dict) -> list[str]:
    return [c for c in colors if not holds(garment["colors"][c], claim)]
