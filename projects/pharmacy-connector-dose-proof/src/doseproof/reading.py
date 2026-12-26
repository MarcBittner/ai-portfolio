"""Reads exported orders by a connector's rules and decides which may be printed.

Standard library only: the downloaded connector carries this file unchanged, so the page and the
pharmacy's own machine cannot read an order differently.
"""
import csv
import io
import itertools
import re
from fractions import Fraction

UNIT = ("name_mg", "mg", "mcg", "name_mcg")
STRENGTH = ("tablet", "dose")
QTY = ("tablets", "doses")
SITE_READINGS = list(itertools.product(UNIT, STRENGTH, QTY))
NEEDED = ("rx", "drug", "strength", "qty", "sig")
MIN_KNOWN = 3
MAX_ROWS = 1000
MCG = {"mcg", "ug", "µg", "μg", "microgram", "micrograms", "mcgs"}
MG = {"mg", "mgs", "milligram", "milligrams"}
WORDS = {"half": Fraction(1, 2), "one": Fraction(1), "two": Fraction(2), "three": Fraction(3), "four": Fraction(4)}
COUNT = r"(\d+\s*/\s*\d+|\d*\.\d+|\d+|half|one|two|three|four)"
# A second active ingredient ("A/B", "A AND B") or a form that is not a tablet. "5 MG/TAB" is neither.
MIXED = re.compile(r"[/+&]\s*(?!tab|cap)[a-z]|\b(?:and|with)\b")
OTHER_FORM = re.compile(r"\b(?:creams?|gels?|ointments?|lotions?|susp\w*|solutions?|soln?|syrups?|drops?|inj\w*|supp\w*|troches?|patch(?:es)?|sprays?)\b")
TABLET = r"(?:tablets?|tabs?|capsules?|caps?)\b"


class Unreadable(ValueError):
    pass


def rows_of(text: str) -> tuple[list[str], list[dict]]:
    text = text.lstrip("\ufeff").strip()
    if not text:
        raise Unreadable("The file is empty.")
    if "\0" in text:
        raise Unreadable("This is not a text file. Export it as CSV.")
    first = text.splitlines()[0]
    sep = max(",;\t|", key=first.count)
    if not first.count(sep):
        raise Unreadable("The first line needs column names, separated by commas, semicolons, tabs or bars.")
    try:
        lines = [r for r in csv.reader(io.StringIO(text), delimiter=sep, skipinitialspace=True) if any(c.strip() for c in r)]
    except csv.Error as e:
        raise Unreadable(f"The file is not a readable table: {e}.") from e
    head = [c.strip() for c in lines[0]]
    if len(set(head)) != len(head):
        raise Unreadable("Two columns have the same name, so it is not clear which one to read.")
    if len(lines) < 2:
        raise Unreadable("The file has column names but no orders.")
    if len(lines) - 1 > MAX_ROWS:
        raise Unreadable(f"The file has {len(lines) - 1} lines. The limit is {MAX_ROWS}.")
    out = []
    for n, r in enumerate(lines[1:], 2):
        if len(r) != len(head):
            raise Unreadable(f"Line {n} has {len(r)} cells, the first line has {len(head)}.")
        out.append({h: c.strip() for h, c in zip(head, r)})
    return head, out


def number(text: str) -> Fraction:
    """A positive plain number. "1,5" could be 1.5 or 15, so only a comma that groups thousands is accepted."""
    t = text.strip()
    if re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d+)?", t):
        t = t.replace(",", "")
    if not re.fullmatch(r"(\d{1,9}(\.\d{0,9})?|\.\d{1,9})", t):
        raise Unreadable(f'"{text[:30]}" is not a plain number')
    v = Fraction(t if not t.endswith(".") else t[:-1])
    if v <= 0:
        raise Unreadable(f'"{text[:30]}" is not above zero')
    return v


def tablets_per_dose(sig: str) -> Fraction | None:
    """How many tablets one dose is, or None when the directions name none or more than one."""
    s = sig.lower()
    if re.search(COUNT + r"\s*(?:-|to|or)\s*" + COUNT + r"\s*" + TABLET, s):
        return None
    found = re.findall(COUNT + r"\s*" + TABLET, s)
    found += re.findall(r"\b(?:and|then|,)\s+" + COUNT + r"\s+(?:at|in|every|with|before|after|daily|once)\b", s)
    values = set()
    for f in found:
        if f in WORDS:
            values.add(WORDS[f])
        else:
            top, _, bottom = f.replace(" ", "").partition("/")
            if bottom and not int(bottom):
                return None
            values.add(Fraction(top) / int(bottom or 1))
    return values.pop() if len(values) == 1 and 0 not in values else None


def unit_in_name(drug: str) -> str:
    found = {("mcg" if u in MCG else "mg") for u in re.findall(r"(?<=[\d\s])(mcgs?|ug|µg|μg|mgs?)\b", drug.lower())}
    return found.pop() if len(found) == 1 else ""


def ingredient_of(drug: str, ingredients: list[dict]) -> dict | None:
    low = drug.lower()
    hits = [i for i in ingredients
            if any(re.search(r"(?<![a-z0-9])" + re.escape(w) + r"(?![a-z0-9])", low) for w in i["words"])]
    return hits[0] if len(hits) == 1 else None


def order_of(row: dict, columns: dict) -> dict:
    get = lambda f: row.get(columns.get(f) or "", "")
    return {"rx": get("rx"), "drug": get("drug"), "strength": get("strength"), "unit": get("unit"), "qty": get("qty"),
            "sig": get("sig")}


def tablet(order: dict, reading: tuple[str, str, str]) -> tuple[Fraction, int]:
    """Milligrams on one tablet's label and how many tablets, by one reading of the export."""
    unit_rule, strength_rule, qty_rule = reading
    strength, qty = number(order["strength"]), number(order["qty"])
    unit = order["unit"].lower().strip(" .")
    if unit in MCG or unit in MG:
        mcg = unit in MCG
    elif unit:
        raise Unreadable(f'unit "{order["unit"][:20]}" is not mg or mcg')
    elif unit_rule in ("mg", "mcg"):
        mcg = unit_rule == "mcg"
    else:
        mcg = (unit_in_name(order["drug"]) or unit_rule.removeprefix("name_")) == "mcg"
    mg = strength / 1000 if mcg else strength
    if strength_rule == "dose" or qty_rule == "doses":
        each = tablets_per_dose(order["sig"])
        if each is None:
            raise Unreadable("the directions do not give one clear number of tablets per dose")
        mg = mg / each if strength_rule == "dose" else mg
        qty = qty * each if qty_rule == "doses" else qty
    if qty.denominator != 1:
        raise Unreadable("the count is not a whole number of tablets")
    return mg, int(qty)


def same(a: tuple, b: tuple) -> bool:
    return int(a[1]) == int(b[1]) and abs(float(a[0]) - float(b[0])) <= 1e-6 * float(b[0])


def show_mg(mg) -> str:
    v = float(mg)
    return f"{v * 1000:.4g} mcg" if v < 0.1 else f"{v:,.4f}".rstrip("0").rstrip(".") + " mg"


def show(t: tuple) -> str:
    return f"{int(t[1])} x {show_mg(t[0])}"


def decide(order: dict, config: dict) -> dict:
    """One new order: a print job, or a reason to hold it. It is printed only when each reading
    that the past orders leave standing gives the same tablet."""
    hold = lambda why, rule="": {"rx": order["rx"], "drug": order["drug"], "why": why, "rule": rule}
    ing = ingredient_of(order["drug"], config["ingredients"])
    if ing is None:
        return hold("No single ingredient on the list matches this drug name.", "ingredient")
    if MIXED.search(order["drug"].lower()) or OTHER_FORM.search(order["drug"].lower()):
        return hold("The drug name points to a second ingredient or to something other than a tablet or capsule.", "form")
    cell, named = order["unit"].lower().strip(" ."), unit_in_name(order["drug"])
    if named and cell in MCG | MG and named != ("mcg" if cell in MCG else "mg"):
        return hold(f"The unit column says {order['unit']}, the drug name says {named}.", "unit")
    try:
        t = tablet(order, tuple(config["reading"]))
        others = {}
        for r in config["standing"]:
            other = tablet(order, tuple(r))
            if not same(other, t):
                others[show(other)] = r
    except Unreadable as e:
        return hold(f"Cannot be read: {e}.", "unreadable")
    if others:
        return hold(f"Could mean {show(t)} or {' or '.join(others)}. The past orders cannot tell.", "reading")
    name, basis = ing["name"], config["basis"].get(ing["name"], [])
    if ing["factor"] != 1 and len(basis) != 1:
        apart = (ing["factor"] - 1) * 100
        return hold(f"Not settled whether {show_mg(t[0])} is {name} or {ing['powder']}. {apart:.1f}% apart.", "basis:" + name)
    top = config["strongest"].get(name)
    if not top:
        return hold(f"No past order proves how a {name} tablet is read.", "unproven")
    if float(t[0]) > 2 * top:
        return hold(f"{show_mg(t[0])} is more than twice the strongest {name} tablet the past orders prove ({show_mg(top)}).", "strongest")
    factor = ing["factor"] if ing["factor"] != 1 and basis[0] == "base" else 1
    if ing["factor"] != 1 and basis[0] == "salt":
        name = ing["powder"]  # the strength is one of the powder, so the label must not call it the base
    return {"rx": order["rx"], "drug": order["drug"], "job": {
        "order": order["rx"], "ingredient": name, "powder": ing["powder"], "label_strength": show_mg(t[0]),
        "label_mg": round(float(t[0]), 9), "powder_mg_per_tablet": round(float(t[0]) * factor, 9), "tablets": t[1]}}


def readings_by_known(orders: list[dict], known: dict) -> dict:
    """For each reading, how many already-made orders it reads as the tablet that was really made."""
    score = {}
    for r in SITE_READINGS:
        n = 0
        for o in orders:
            try:
                n += same(tablet(o, r), known[o["rx"]])
            except Unreadable:
                pass
        score[r] = n
    return score


def run(text: str, config: dict) -> dict:
    """One export file. Orders already made come first: if they now read differently, nothing is printed."""
    out = {"stop": None, "proposal": None, "print": [], "held": [], "skipped": [], "known_read": 0, "known_changed": []}
    head, rows = rows_of(text)
    missing = [config["columns"].get(f) or f for f in NEEDED if (config["columns"].get(f) or "") not in head]
    unit_col = config["columns"].get("unit")
    if unit_col and unit_col not in head:
        missing.append(unit_col)
    if missing:
        out["stop"] = f"The export no longer has the column {', '.join(missing)}. Nothing was printed."
        return out
    orders = [order_of(r, config["columns"]) for r in rows]
    known = config["known"]
    seen = [o for o in orders if known.get(o["rx"])]
    if len(seen) < MIN_KNOWN:
        out["stop"] = (f"Only {len(seen)} orders in this file were made before, and the check needs {MIN_KNOWN}. "
                       "Export the last few days together with today. Nothing was printed.")
        return out
    score = readings_by_known(seen, known)
    now = tuple(config["reading"])
    best = max(score.values())
    out["known_read"] = len(seen)
    trusted = lambda n: n >= MIN_KNOWN and 4 * (len(seen) - n) <= len(seen)
    changed = []
    for o in seen:
        try:
            t = tablet(o, now)
            if not same(t, known[o["rx"]]):
                changed.append({"rx": o["rx"], "drug": o["drug"], "made": show(known[o["rx"]]), "reads": show(t)})
        except Unreadable as e:
            changed.append({"rx": o["rx"], "drug": o["drug"], "made": show(known[o["rx"]]), "reads": f"cannot be read: {e}"})
    if best > score[now] or not trusted(score[now]):
        # The reading nearest to the present one, so that a rule no order speaks about stays as it was.
        new = max((r for r in SITE_READINGS if score[r] == best), key=lambda r: sum(a == b for a, b in zip(r, now)))
        out["known_changed"] = changed
        out["stop"] = f"{len(changed)} of {len(seen)} orders that were already made now read as a different tablet. "
        if best == score[now] or not trusted(best):
            out["stop"] += "No other reading explains them, so ask the pharmacy what changed in the export. Nothing was printed."
            return out
        out["stop"] += "The export changed its meaning. Nothing was printed."
        out["proposal"] = {"reading": list(new), "standing": [list(r) for r in SITE_READINGS if score[r] > best - 2],
                           "fits": best, "fits_now": score[now], "of": len(seen)}
        return out
    amended = {c["rx"]: c for c in changed}
    count = {}
    for o in orders:
        count[o["rx"]] = count.get(o["rx"], 0) + 1
    for o in orders:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,39}", o["rx"]):
            out["held"].append({"rx": o["rx"][:40], "drug": o["drug"], "why": "The order number is missing or not usable.", "rule": "rx"})
        elif o["rx"] in amended:
            c = amended[o["rx"]]
            out["held"].append({"rx": o["rx"], "drug": o["drug"], "rule": "amended",
                                "why": f"Changed after it was made: made {c['made']}, now reads {c['reads']}."})
        elif o["rx"] in known:
            out["skipped"].append({"rx": o["rx"], "drug": o["drug"], "why": "Already made."})
        elif count[o["rx"]] > 1:
            out["held"].append({"rx": o["rx"], "drug": o["drug"], "why": "The same order number is in the file twice.", "rule": "twice"})
        else:
            d = decide(o, config)
            out["print" if "job" in d else "held"].append(d)
    return out
