"""The words and sums the page shows. Every number here comes out of the calculation."""

import csv
import io
import math
from datetime import date

from . import calc, change, hall, sites

UNIT = {t[0]: t[3] for t in hall.TYPES}
NAME = {t[0]: t[1] for t in hall.TYPES}
MEANING = {t[0]: t[2] for t in hall.TYPES}
PER_PLACE = {"tap": "2 a cabinet", "busway": "2 a row", "pipe": "1 a row", "floor": "a cabinet place"}


def num(x, digits=0):
    return f"{x:,.{digits}f}"


def up(x):
    return num(math.ceil(x - 1e-6))


def size(key, value):
    return f"{value:,} {UNIT[key]}"


def day(d):
    d = date.fromisoformat(d) if isinstance(d, str) else d
    return f"{d:%B} {d.day}, {d.year}"


def need_text(key, need):
    n = up(need[key])
    return {
        "tap": f"{n} A on each feed", "busway": f"{n} A on each busway", "ups": f"{n} kW on the worst one",
        "generator": f"{n} kW each", "transformer": f"{n} kVA each", "cdu": f"{n} kW each",
        "pipe": f"{n} kW of heat into water a row", "air": f"{n} kW each", "floor": f"{n} kg a place",
    }[key]


def has_text(key):
    each = size(key, hall.REV7[key])
    return f"{hall.COUNT[key]} of {each}" if hall.COUNT[key] < 48 and key not in ("busway", "pipe") else each


def unit_lines(cab, s):
    """The worst power unit written out row by row."""
    sums, kw = s["sums"], cab["kw"]
    lost, unit = sums["lost"], sums["carrier"]
    parts, total = [], 0.0
    for number, (pair, cabinets) in enumerate(zip(hall.ROW_PAIRS, s["rows"]), 1):
        if unit not in pair:
            continue
        whole = lost in pair
        load = cabinets * kw if whole else cabinets * kw / 2
        total += load
        parts.append(f"row {number} ({'all of it' if whole else 'half'}) {num(load)} kW")
    plant = (sums["pumps"] + sums["fans"]) / 3
    return [
        f"Lose power unit {lost}. Power unit {unit} then carries: " + ", ".join(parts) + ".",
        f"Plus a third of pumps {num(sums['pumps'])} kW and fans {num(sums['fans'])} kW: {num(plant)} kW.",
        (f"Together {num(total + plant, 1)} kW, rounded up to {up(total + plant)} kW. The average of four "
         f"units would be "
        f"{num(sums['ups_total'] / 4)} kW, which nothing ever is."),
    ]


def sum_lines(key, cab, s):
    sums, need, kw = s["sums"], s["need"], cab["kw"]
    amps = f"{num(sums['amps'], 1)} A"
    share = f"{cab['water_share']:.0%}"
    if key == "tap":
        return [f"{kw} kW × 1,000 ÷ (1.732 × 415 V × 0.95) = {amps} when the other feed is lost.",
                f"{amps} ÷ 0.80 = {up(need[key])} A."]
    if key == "busway":
        return [(f"One busway alone carries the row: {sums['fullest']} cabinets × {amps} = "
                f"{num(sums['fullest'] * sums['amps'])} A."), f"÷ 0.80 = {up(need[key])} A."]
    if key == "ups":
        return unit_lines(cab, s)
    if key in ("generator", "transformer"):
        first = (f"Power units {num(sums['ups_total'])} kW (cabinets {num(sums['n'] * kw)} kW, pumps "
                 f"{num(sums['pumps'])} kW, fans {num(sums['fans'])} kW) ÷ 0.96 + 5% of {num(sums['n'] * kw)} kW for the "
                 f"coolers outside = {num(sums['total'])} kW.")
        if key == "generator":
            return [first, (f"Four of five must do: {num(sums['total'] / 4)} kW each, at most 90% of the "
                           f"size: {up(need[key])} kW.")]
        return [first, (f"÷ 0.95 = {num(sums['total'] / 0.95)} kVA. Two of three must do: "
                       f"{up(need[key])} kVA each.")]
    if key == "cdu":
        return [f"{sums['n']} × {kw} kW × {share} = {num(sums['water'])} kW into water.",
                f"Four of five must do: {up(need[key])} kW each. Their pumps draw 2% of their size."]
    if key == "air":
        return [f"{num(sums['n'] * kw)} kW − {num(sums['water'])} kW = {num(sums['air'])} kW into the air.",
                f"Five of six must do: {up(need[key])} kW each. Their fans draw 4% of their size."]
    if key == "pipe":
        lines = [(f"{sums['fullest']} × {kw} kW × {share} = {num(need[key])} kW a row, at 1.5 liters a minute "
                 f"for each kW = {num(need[key] * 1.5)} liters a minute.")]
        for inch, bore in hall.BORE_MM.items():
            flow = calc.pipe_limit(inch) * 1.5
            lines.append(f"{inch} inch: π ÷ 4 × ({bore / 1000} m)² × 3 m/s = {num(flow)} liters a minute, "
                         f"÷ 1.5 = {num(math.floor(calc.pipe_limit(inch)))} kW.")
        return lines
    return [f"One cabinet weighs {num(cab['kg'])} kg. The floor of revision 7 carries 1,500 kg a place."]


def type_rows(cab, study):
    rows = []
    first = study["rounds"][0]["need"]
    for key in hall.KEYS:
        new = study["sizes_at_48"][key]
        if new is None:
            status, word = "none", "no size large enough"
        elif key in study["chain_only"]:
            status, word = "chain", "too small only after the other changes"
        elif key in study["changed"]:
            status, word = "small", "too small"
        else:
            status, word = "fits", "fits"
        sums = sum_lines(key, cab, study)
        if key in study["chain_only"]:
            if key == "generator":
                early = first[key] * hall.GENERATOR_LIMIT
                limit = hall.REV7[key] * hall.GENERATOR_LIMIT
                sums.insert(0, f"Before the other changes each carried {num(early)} kW of the {num(limit)} "
                               "kW allowed, and fitted.")
            else:
                sums.insert(0, f"Before the other changes it needed {up(first[key])} {UNIT[key]} and fitted.")
        rows.append({
            "key": key, "name": NAME[key], "meaning": MEANING[key], "need": need_text(key, study["need"]),
            "has": has_text(key), "status": status, "word": word,
            "new": "none in the list" if new is None else "keeps" if status == "fits" else size(key, new),
            "sum": sums + [(f"Sizes that can be bought: "
                           f"{', '.join(f'{v:,}' for v in hall.SIZES[key])} {UNIT[key]}.")],
        })
    return rows


def headline(study):
    n, k = study["cabinets"], len(study["changed"])
    none = " or ".join(NAME[x].lower() for x in study["none"])
    if n == 48:
        return (f"48 of these cabinets fit, if {k} of 9 equipment types change." if k
                else "48 of these cabinets fit the hall as it is.")
    if n:
        return (f"Only {n} of these cabinets fit, not 48: the list has no {none} size large enough "
                "for all of them.")
    return f"None of these cabinets fit: the list has no {none} size large enough."


def water_line(line, cab):
    verb = "needs a chiller" if line["chiller"] else "no chiller needed"
    return (f"Hottest design day {line['outdoor_c']} C, so water without a chiller is {line['free_c']} C. "
            f"The cabinet takes up to {cab['max_water_c']} C: {verb}.")


def site_cards(cab, study, lines):
    out = []
    for key, line in lines.items():
        n, text, facts = line["cabinets"], [], []
        if key in ("north", "east"):
            verdict = "Takes revision 8" if n else "Cannot take revision 8"
            holds = f"{n} new cabinets"
            if key == "north":
                text.append("The whole of revision 8 is ordered new.")
            elif not line["orders"]:
                text.append("Its ordered generators and transformers already have the right size.")
            for o in line["orders"]:
                text.append(
                    f"Change the order of {o['count']} {NAME[o['type']].lower()}s from "
                    f"{size(o['type'], o['old'])} to {size(o['type'], o['new'])}. Made-up lead time "
                    f"{o['lead_weeks']} weeks: they arrive {day(o['arrives'])}, {o['weeks_late']} weeks after "
                    f"they are needed on {day(o['needed'])}.")
        elif key == "south" and line["kind"] == "takes":
            verdict, holds = "Takes revision 8", f"{n} new cabinets"
            text.append("What is delivered and poured is large enough.")
        elif key == "south":
            verdict, holds = "Keeps an exception", f"{n} new cabinets"
            names = " and ".join(NAME[x].lower() for x in line["stopped_by"]) or "delivered equipment"
            if "floor" in line["stopped_by"]:
                reason = (f"The poured floor stops South first: 1,500 kg a place, the cabinet weighs "
                          f"{num(cab['kg'])} kg.")
            else:
                reason = f"The delivered {names} is too small for more than {n}."
            facts = [["Reason", reason], ["Owner", "South site lead (made up)"],
                     ["Ends", "For the life of the site"]]
            aside = line["floor_aside"]
            if "floor" in line["stopped_by"]:
                kept, new = aside["kept_cooling"], aside["new_cooling"]
                if new < kept:
                    text.append(
                        f"Even with a stronger floor, the delivered power units would allow {kept} cabinets "
                        f"with the old water cooling units, but only {new} with revision 8's larger ones: "
                        "larger pumps take more power.")
                else:
                    text.append(f"Even with a stronger floor, the delivered power units allow only {kept}.")
        else:
            verdict, holds = "Keeps an exception", f"{n} of today's cabinets"
            facts = [["Reason", "In service. Nothing is touched."],
                     ["Owner", "West site operations (made up)"],
                     ["Ends", "When its cabinets are replaced"]]
            text.append("If the new cabinet came here, its water would "
                        + ("need a chiller in this hot climate." if line["chiller"] else
                           "still need no chiller."))
        out.append({"site": line["site"], "state": line["state"], "verdict": verdict, "holds": holds,
                    "facts": facts, "text": text, "water": water_line(line, cab)})
    return out


def count_text(c):
    return (f"Tried on {c['tried']} other made-up cabinets: {c['fit']} fit the hall as it is. Of the "
            f"{c['not_fit']} that do not, {c['under_total']} stay under the hall's total power of "
            f"{num(c['total_kw'])} kW and are stopped by something else. Two separate calculations agree "
            f"in {c['agree']} of {c['tried']}.")


def count_detail(c):
    stops = [f"{NAME[k]}: too small for {v}" + (f", {c['only_chain'][k]} of them only after the other changes"
                                                if c["only_chain"][k] else "")
             for k, v in c["stops"].items()]
    disagree = [f"Cabinet {d['number']}: the first calculation holds {d['first']}, the second {d['second']}."
                for d in c["disagree"]]
    return {"stops": stops, "disagree": disagree,
            "chain": f"{c['through_chain']} of the {c['not_fit']} have a type that fails only through the "
                     "chain of other changes."}


def today_rows():
    study = calc.study(hall.TODAY)
    return [{"name": NAME[r["key"]], "need": r["need"], "has": r["has"], "word": r["word"]}
            for r in type_rows(hall.TODAY, study)]


def result(state):
    request = change.find(state, state["current"])
    if not request:
        return None
    cab = request["figures"]
    study = calc.study(cab)
    lines = sites.lines(cab, study)
    return {
        "choice": request["choice"], "headline": headline(study), "types": type_rows(cab, study),
        "sites": site_cards(cab, study, lines), "rows": list(study["rows"]),
        "request": request | {"date_text": day(request["date"]),
                              "signed_by": change.SIGNERS["head"] if request["status"] != "open" else None},
    }


def equipment_csv(request):
    cab = request["figures"]
    study = calc.study(cab)
    lines = sites.lines(cab, study)
    orders = {o["type"]: o for o in lines["east"]["orders"]}
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["Equipment", "How many in a hall", "Unit", "Revision 7", "Revision 8", "North",
                     "East", "South", "West", "East new lead time weeks", "East arrives"])
    for key in hall.KEYS:
        order = orders.get(key)
        writer.writerow(
            [NAME[key], hall.COUNT[key], UNIT[key], hall.REV7[key], study["sizes"][key],
             *(lines[s]["sizes"][key] for s in ("north", "east", "south", "west")),
             order["lead_weeks"] if order else "", order["arrives"] if order else ""])
    return out.getvalue()
