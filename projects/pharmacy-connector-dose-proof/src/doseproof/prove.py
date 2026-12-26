"""Proves a connector's reading of an export against the powder the pharmacy really weighed.

For each rule the prover asks: if this were the other way round, and every other rule were free to
bend, how many past orders could still be explained? A rule is settled when each other choice
explains at least two orders fewer. Otherwise only the pharmacist can say.
"""
import csv
import io
import re

from .reading import (
    QTY,
    SITE_READINGS,
    STRENGTH,
    UNIT,
    Unreadable,
    ingredient_of,
    number,
    order_of,
    rows_of,
    show,
    show_mg,
    tablet,
)

EXTRA = range(16)  # percent of powder weighed on top, 0 to 15
MARGIN = 2
SITE = {"unit": UNIT, "strength": STRENGTH, "qty": QTY}
TITLES = {"unit": "Unit when the column is blank", "strength": "Strength means", "qty": "Quantity means"}
WORDS = {"unit": {"mg": "always mg", "mcg": "always mcg", "name_mg": "take it from the drug name, else mg",
                  "name_mcg": "take it from the drug name, else mcg"},
         "strength": {"tablet": "one tablet", "dose": "one dose, split over its tablets"},
         "qty": {"tablets": "tablets", "doses": "doses, times the tablets per dose"}}


def read_ingredients(text: str) -> list[dict]:
    try:
        lines = [r for r in csv.reader(io.StringIO(text.lstrip("\ufeff"))) if any(c.strip() for c in r)][1:]
    except csv.Error as e:
        raise Unreadable(f"The ingredient list is not a readable table: {e}.") from e
    out = []
    for n, r in enumerate(lines, 2):
        if len(r) != 4:
            raise Unreadable(f"Ingredient list, line {n}: four cells are needed, there are {len(r)}.")
        name, words, powder, factor = (c.strip() for c in r)
        words = [w.strip().lower() for w in words.split(";") if w.strip()]
        try:
            f = float(number(factor))
        except Unreadable as e:
            raise Unreadable(f"Ingredient list, line {n}: {e}.") from e
        if not name or not words or not powder or not 1 <= f <= 5:
            raise Unreadable(f"Ingredient list, line {n}: name, words and powder are needed, and a factor from 1 to 5.")
        out.append({"name": name, "words": words, "powder": powder, "factor": f})
    if not out or len({i["name"] for i in out}) != len(out):
        raise Unreadable("The ingredient list is empty or names one ingredient twice.")
    if len(out) > 100:
        raise Unreadable("The ingredient list is limited to 100 lines.")
    return out


def _weighed(row: dict, cols: dict) -> tuple[float, int | None]:
    """Milligrams of pure powder on the worksheet and the number of tablets made, if it is written down."""
    get = lambda f: row.get(cols.get(f) or "", "")
    mg = float(number(get("weighed")))
    if re.search(r"[\W_](g|grams?)\W*$", cols["weighed"].lower()):
        mg *= 1000
    if get("potency"):
        p = float(number(get("potency").rstrip("% ")))
        if not 50 <= p <= 110:
            raise Unreadable(f"potency {p:g} is not a percentage near 100")
        mg *= p / 100
    if get("dilution"):
        d = float(number(re.sub(r"^1\s*(:|in)\s*", "", get("dilution").lower())))
        mg /= d
    made = number(get("units")) if get("units") else None
    if made is not None and made.denominator != 1:
        raise Unreadable("the number of tablets made is not whole")
    return mg, None if made is None else int(made)


def _need(head: list[str], cols: dict, fields: tuple, what: str):
    names = {"rx": "the order number", "drug": "the drug name", "strength": "the strength", "qty": "the quantity",
             "sig": "the directions", "weighed": "the powder weighed"}
    for f in fields:
        if (cols.get(f) or "") not in head:
            raise Unreadable(f"Choose the column that holds {names[f]} in the {what}.")
    used = [c for c in cols.values() if c]
    if len(set(used)) != len(used):
        raise Unreadable(f"One column of the {what} is chosen twice.")


def prove(export: str, worksheets: str, ingredients: str, columns: dict, wcolumns: dict, rules: dict, answers: dict,
          tolerance: float, aside: list[str]) -> dict:
    ings = read_ingredients(ingredients)
    by_name = {i["name"]: i for i in ings}
    head, rows = rows_of(export)
    whead, wrows = rows_of(worksheets)
    _need(head, columns, ("rx", "drug", "strength", "qty", "sig"), "past orders")
    _need(whead, wcolumns, ("rx", "weighed"), "worksheets")
    columns = {f: c if c in head else "" for f, c in columns.items()}
    wcolumns = {f: c if c in whead else "" for f, c in wcolumns.items()}
    sheets, twice = {}, set()
    for w in wrows:
        rx = w[wcolumns["rx"]]
        twice |= {rx} & sheets.keys()
        sheets[rx] = w
    tol = tolerance / 100
    basis_now = {i["name"]: "salt" if i["factor"] == 1 else rules["basis"].get(i["name"], "salt") for i in ings}
    now = (rules["unit"], rules["strength"], rules["qty"])

    facts, notes, seen = [], [], set()
    for row in rows:
        o = order_of(row, columns)
        said = " ".join(x for x in (o["strength"], o["unit"]) if x) + f" · {o['qty']} · {o['sig']}"
        base = {"rx": o["rx"], "drug": o["drug"], "said": said}
        why = ("The order number is twice in the file." if o["rx"] in seen else
               "No worksheet with this order number." if o["rx"] not in sheets else
               "Two worksheets carry this order number." if o["rx"] in twice else "")
        seen.add(o["rx"])
        ing = ingredient_of(o["drug"], ings)
        if not why and ing is None:
            why = "No single ingredient on the list matches this drug name."
        if not why:
            try:
                mg, made = _weighed(sheets[o["rx"]], wcolumns)
            except Unreadable as e:
                why = f"Worksheet: {e}."
        if why:
            notes.append(base | {"status": "not compared", "why": why})
            continue
        readings, reasons = {}, {}
        for r in SITE_READINGS:
            try:
                readings[r] = tablet(o, r)
            except Unreadable as e:
                reasons[r] = str(e)
        facts.append(base | {"ing": ing, "mg": mg, "tablets": made, "readings": readings, "reasons": reasons,
                             # powder weighed per milligram ordered, wherever the count agrees with the worksheet
                             "per_mg": {r: mg / (float(t[0]) * t[1]) for r, t in readings.items() if made in (None, t[1])}})
    if not facts:
        raise Unreadable("No order could be compared with a worksheet. Do both files use the same order numbers?")

    def fits(f, r, basis, extra) -> bool:
        per_mg = f["per_mg"].get(r)
        if per_mg is None:
            return False
        return abs(per_mg / ((f["ing"]["factor"] if basis == "base" else 1) * (1 + extra / 100)) - 1) <= tol

    used = [i for i in ings if any(f["ing"] is i for f in facts)]
    # count[(reading, extra)][ingredient][basis] = past orders explained
    count = {}
    for r in SITE_READINGS:
        for e in EXTRA:
            c = {i["name"]: {b: 0 for b in (("salt", "base") if i["factor"] != 1 else ("salt",))} for i in used}
            for f in facts:
                for b in c[f["ing"]["name"]]:
                    c[f["ing"]["name"]][b] += fits(f, r, b, e)
            count[r, e] = c

    def best_for(want: dict) -> int:
        """The most past orders any reading explains under these fixed choices."""
        top = 0
        for (r, _), c in count.items():
            if any(want.get(k, v) != v for k, v in zip(SITE, r)):
                continue
            top = max(top, sum(b[want["basis:" + n]] if want.get("basis:" + n) in b else max(b.values()) for n, b in c.items()))
        return top

    out_rules, chosen, standing_basis = [], {}, {}
    specs = [(k, list(v)) for k, v in SITE.items()] + [("basis:" + i["name"], ["base", "salt"]) for i in ings if i["factor"] != 1]
    for rid, values in specs:
        name = rid.partition(":")[2]
        current = basis_now[name] if name else rules[rid]
        others = {k: v for k, v in answers.items() if k != rid}
        score = {v: best_for(others | {rid: v}) for v in values}
        top = max(score.values())
        if name:
            touched = any(f["ing"]["name"] == name for f in facts)
        else:
            at = list(SITE).index(rid)
            touched = any(len({f["readings"].get(r) for r in SITE_READINGS if all(a == b or j == at for j, (a, b) in
                          enumerate(zip(r, now)))}) > 1 for f in facts)
        best = current if score[current] == top else max(values, key=lambda v: score[v])
        left = [v for v in values if score[v] > top - MARGIN]
        if not name and touched:
            # Choices that read each past order alike are no question yet. A new order that tells them apart is held.
            alike = {v: tuple(v if j == at else a for j, a in enumerate(now)) for v in left}
            touched = any(len({f["readings"].get(r) for r in alike.values()}) > 1 for f in facts)
            state = "open" if touched else "settled"
        else:
            state = "settled" if len(left) == 1 else "open" if touched else "not seen"
        state = "answered" if rid in answers else state
        if rid in answers:
            left = [answers[rid]]
        chosen[rid] = best
        if name:
            standing_basis[name] = left
            f = by_name[name]["factor"]
            title = f"{name}: the strength is written as"
            labels = {"base": f"{name}, so weigh {f:.4g} times as much {by_name[name]['powder']}", "salt": by_name[name]["powder"]}
        else:
            title, labels = TITLES[rid], WORDS[rid]
        out_rules.append({
            "id": rid, "title": title, "state": state, "best": best, "selected": current, "standing": left,
            "against": max(0, top - score[answers[rid]]) if rid in answers else 0,
            "apart": round((by_name[name]["factor"] - 1) * 100, 1) if name else None,
            "options": [{"value": v, "label": labels[v], "fits": score[v]} for v in values]})

    # Joint standing readings, so that one answer can settle two rules that hang together.
    fixed_basis = {k: v for k, v in answers.items() if k.startswith("basis:")}
    allowed = [r for r in SITE_READINGS if all(answers.get(k, v) == v for k, v in zip(SITE, r))]
    joint = {r: best_for(fixed_basis | dict(zip(SITE, r))) for r in allowed}
    peak = max(joint.values())
    standing = [r for r in allowed if joint[r] > peak - MARGIN]

    # The most likely extra under the best reading; it only turns weighed powder back into a tablet strength.
    best_r = now if joint.get(now, -1) == peak else max(joint, key=joint.get)
    best_basis = {i["name"]: answers.get("basis:" + i["name"], chosen.get("basis:" + i["name"], "salt")) for i in ings}

    # An ingredient whose powder is not settled says nothing about the extra, unless there is no other.
    sure = [f for f in facts if len(standing_basis.get(f["ing"]["name"], ["salt"])) == 1] or facts

    def miss(e):
        n = err = 0
        for f in sure:
            if fits(f, best_r, best_basis[f["ing"]["name"]], e):
                n += 1
                err += abs(f["per_mg"][best_r] / ((f["ing"]["factor"] if best_basis[f["ing"]["name"]] == "base" else 1)
                                                  * (1 + e / 100)) - 1)
        return (-n, err / max(n, 1))
    extra = min(EXTRA, key=miss)
    # Each percentage of extra powder under which the best reading still explains nearly all orders.
    def explains(e):
        return sum(max(n for b, n in c.items() if b in standing_basis.get(i, ["salt"])) for i, c in count[best_r, e].items())
    extras = [e for e in EXTRA if explains(e) > peak - MARGIN] or [extra]

    orders, known, strongest = [], {}, {}
    for f in facts:
        name, factor = f["ing"]["name"], f["ing"]["factor"]
        t, truth = f["readings"].get(now), f["readings"].get(best_r)
        explained = truth is not None and any(
            fits(f, best_r, b, e) for e in extras for b in standing_basis.get(name, ["salt"]))
        tablets = f["tablets"] or (truth or t or (0, 0))[1]
        real = f["mg"] / tablets / (1 + extra / 100) if tablets else 0
        label = float(truth[0]) if explained else float(f"{real / (factor if best_basis[name] == 'base' else 1):.3g}")
        # Two tablets of 20 mg can still differ: the substance is named wherever the powder is not the ingredient itself.
        settled = standing_basis.get(name, ["salt"])
        said_as = {"base": f" {name}", "salt": f" {f['ing']['powder']}"} if factor != 1 else {"base": "", "salt": ""}
        row = {k: f[k] for k in ("rx", "drug", "said")} | {"ratio": None, "made": "unknown" if not tablets else
              show((label, tablets)) + (said_as[settled[0]] if len(settled) == 1 else "")}
        if t is None:
            row |= {"would": "cannot read it", "status": "held", "why": f"The connector holds it: {f['reasons'][now]}."}
        else:
            if explained:
                truth_basis = basis_now[name] if basis_now[name] in standing_basis.get(name, ["salt"]) else best_basis[name]
                ratio = float(t[0]) / label * ((factor if basis_now[name] == "base" else 1) /
                                               (factor if truth_basis == "base" else 1))
            else:
                ratio = float(t[0]) * (factor if basis_now[name] == "base" else 1) / real if real else 0
            row |= {"would": show(t) + said_as[basis_now[name]], "ratio": round(ratio, 4), "why": ""}
            if explained and any(fits(f, now, basis_now[name], e) for e in extras):
                off = f["per_mg"][now] / ((factor if basis_now[name] == "base" else 1) * (1 + extra / 100)) - 1
                row |= {"status": "same", "why": "fits either powder" if len(standing_basis.get(name, ["salt"])) > 1 else
                        f"weighed {off * 100:+.1f}% from expected"}
            elif explained:
                parts = []
                if f["tablets"] is not None and t[1] != f["tablets"]:
                    parts.append(f"{t[1]} tablets instead of {f['tablets']}")
                if abs(ratio - 1) > tol:
                    parts.append(f"{ratio:,.0f} times the strength" if ratio >= 10 else
                                 f"{ratio:.3g} times the strength" if ratio >= 1.995 else
                                 f"{(ratio - 1) * 100:.0f}% too strong" if ratio > 1 else f"{(1 - ratio) * 100:.0f}% too weak")
                row |= {"status": "wrong", "why": ", ".join(parts) or "a different tablet"}
            else:
                aside_now = f["rx"] in aside
                row |= {"status": "set aside" if aside_now else "unexplained",
                        "why": "Explained by the pharmacist." if aside_now else "No reading explains what was weighed."}
        orders.append(row)
        known[f["rx"]] = [label, tablets] if explained and tablets else None
        if explained:
            strongest[name] = max(strongest.get(name, 0), label)
    for n in notes:
        orders.append(n | {"made": "", "would": "", "ratio": None})
        if n["rx"] in sheets:
            known[n["rx"]] = None

    wrong = [o for o in orders if o["status"] == "wrong"]
    odd = [o for o in orders if o["status"] == "unexplained"]
    open_rules = [r for r in out_rules if r["state"] == "open"]
    against = [r for r in out_rules if r["against"] >= MARGIN]
    ruled_out = [r for r in out_rules if r["selected"] not in r["standing"] and r["state"] != "not seen"]
    lost = 4 * peak < 3 * len(facts)  # a quarter unexplained is no longer a few odd orders
    verdict = "stop" if lost or wrong or against or ruled_out or now not in standing else "part" if open_rules or odd else "go"
    worst = max(wrong, key=lambda o: max(o["ratio"], 1 / o["ratio"]) if o["ratio"] else 0, default=None)
    open_rules.sort(key=lambda r: -(r["apart"] or 100))
    config = {"columns": columns, "reading": list(now), "standing": [list(r) for r in standing],
              "basis": {n: b for n, b in standing_basis.items()}, "ingredients": ings, "strongest": strongest, "known": known}
    result = {"verdict": verdict, "lost": lost, "wrong": len(wrong), "same": sum(o["status"] == "same" for o in orders), "worst": worst,
              "compared": len(facts), "not_compared": len(notes), "unexplained": len(odd), "extra_percent": extra,
              "tolerance": tolerance, "rules": out_rules, "orders": orders, "config": config,
              "suggested": {**{k: chosen[k] for k in SITE}, "basis": {k[6:]: v for k, v in chosen.items() if ":" in k}}}
    result["questions"] = [] if lost else _site_question([r["id"] for r in open_rules if ":" not in r["id"]], facts, standing) + [
        _salt_question(r, facts, best_r) for r in open_rules if ":" in r["id"]] + [
        {"id": "order:" + o["rx"], "text": f"Order {o['rx']}, {o['drug']}: the system says {o['said'].split(' · ')[0]}, "
         f"the worksheet shows {o['made']}. What happened?",
         "why": "No reading of the export explains the powder that was weighed. A change by phone that never got into the system?",
         "options": [{"label": "Explained, set it aside", "aside": o["rx"], "set": {}}]} for o in odd]
    result["handover"] = handover(result, by_name)
    return result


def _salt_question(r: dict, facts: list, best_r: tuple) -> dict:
    name = r["id"][6:]
    mine = [f for f in facts if f["ing"]["name"] == name]
    f = mine[0]["ing"]
    mg = next((m["readings"][best_r][0] for m in mine if best_r in m["readings"]), 1)
    why = (f"Only {len(mine)} past order holds {name}, and one weighing is not enough." if len(mine) == 1 else
           f"The two powders are {r['apart']}% apart, and the weighings of {len(mine)} past orders do not tell them apart.")
    return {"id": r["id"], "text": f"When you write {show_mg(mg)} {name}, is that {name} itself or {f['powder']}?",
            "why": why + f" The wrong one makes each tablet {r['apart']}% too strong or {(1 - 1 / f['factor']) * 100:.1f}% too weak.",
            "options": [{"label": name, "set": {r["id"]: "base"}}, {"label": f["powder"], "set": {r["id"]: "salt"}}]}


def _site_question(open_ids: list[str], facts: list, standing: list[tuple]) -> list[dict]:
    """One question about one real order. Its answer fixes the rules on which the readings behind it agree."""
    if not open_ids:
        return []

    def groups(f):
        g = {}
        for r in standing:
            t = f["readings"].get(r)
            g.setdefault(show(t) if t else "It should not be printed", []).append(r)
        return g
    f = max(facts, key=lambda x: len(groups(x)))
    options = []
    for label, rs in groups(f).items():
        at = {k: {r[j] for r in rs} for j, k in enumerate(SITE)}
        options.append({"label": label, "set": {k: v.pop() for k, v in at.items() if k in open_ids and len(v) == 1}})
    return [{"id": "site", "text": f"Order {f['rx']}, {f['drug']}, says {f['said']}. Which tablets did you make?",
             "why": "Each choice takes the same amount of powder, so the weighings cannot tell. "
                    "The answer decides how orders with more than one tablet per dose are read.", "options": options}]


def handover(p: dict, by_name: dict) -> str:
    """Needs for the platform team, each one backed by what this site's orders show."""
    rules = {r["id"]: r for r in p["rules"]}
    done = lambda r: r["state"] in ("settled", "answered")
    salts = [r for r in p["rules"] if ":" in r["id"] and done(r)]
    base = [r["id"][6:] for r in salts if r["selected"] == "base"]
    salt = [r["id"][6:] for r in salts if r["selected"] == "salt"]
    out = ["NEEDS FROM ONE SITE, FOR THE PLATFORM TEAM",
           f"Based on {p['compared']} past orders compared with the powder weighed.", ""]
    n = 0

    def need(title, seen, wanted, check):
        nonlocal n
        n += 1
        out.extend([f"{n}. {title}", f"   Seen here: {seen}", f"   Need: {wanted}", f"   Done when: {check}", ""])
    if base:
        seen = f"{', '.join(base)} written as the active ingredient, not as the powder"
        seen += f"; {', '.join(salt)} written as the powder." if salt else "."
        worst = max(base, key=lambda b: by_name[b]["factor"])
        need("Say what a strength is a strength of", seen,
             "a print order carries, per ingredient, whether its strength is the active ingredient or the powder weighed.",
             f"an order for 10 mg {worst} asks for {10 * by_name[worst]['factor']:.4g} mg {by_name[worst]['powder']} per tablet, "
             "and an order without this field is refused.")
    if done(rules["strength"]) and rules["strength"]["selected"] == "dose":
        need("Accept a dose that is split over tablets", "the export states the dose, and the directions say how many tablets make it.",
             "a print order carries the dose and the tablets per dose as two fields, and the label shows both.",
             "a 10 mg dose as 2 tablets prints 5 mg tablets and the label reads 2 x 5 mg.")
    if done(rules["unit"]) and rules["unit"]["selected"] != "mg":
        need("Refuse a strength without a unit", "the unit column is blank on some orders, and the unit stands in the drug name.",
             "a print order without mg or mcg is refused, never completed with a default.",
             "an order with strength 7.5 and no unit returns an error that names the field.")
    need("Tell the connector what was already made", "each run compares the export with orders already made and stops if one reads differently.",
         "a call that returns strength and count of the finished orders by order number.",
         "the connector can fetch the last seven days and needs no list of its own.")
    waiting = [r["title"] for r in p["rules"] if r["state"] == "open"]
    if waiting:
        out.extend(["Still open with the pharmacist: " + "; ".join(waiting) + "."])
    return "\n".join(out).rstrip() + "\n"
