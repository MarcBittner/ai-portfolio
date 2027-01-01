from shelfcheck.read import with_check_digit

FIRMS = ("ours", "b", "c")


def code(n):
    return with_check_digit(f"299{n:09d}")


def row(number, description, unit="EA", pack="", barcode="", price="2.00", shelf=0, used=1300):
    return {"part_number": number, "description": description, "unit": unit, "pack_size": pack, "barcode": barcode,
            "price": price, "on_shelf": str(shelf), "used_13_weeks": str(used), "sold_last_month": "0"}


def lists(ours=(), b=(), c=()):
    return {"ours": list(ours), "b": list(b), "c": list(c)}


def together(result):
    """Sets of part numbers that ended up as one product."""
    return {frozenset(m["part_number"] for m in p["members"]) for p in result["products"] if len(p["members"]) > 1}
