"""The count on 30 other made-up shops. The only module that opens the right answers."""

import json

from breadrows import features, loader, maker, proof, run

SETS = ("check1", "check2")
KIND_NAMES = {
    "swapped": "Quantity and price swapped", "comma": "Comma for a decimal point",
    "no_qty": "Quantity missing", "merged": "Two lines run into one",
    "lost_sign": "Return with its minus sign lost", "twice": "Line sent twice",
    "cut_name": "Bread name cut off", "cut_same_price": "Cut name, two breads at one price",
    "date_swapped": "Day and month swapped", "hand_note": "Note typed by hand",
}


def right_answers(set_name):
    return json.loads((maker.DATA / set_name / "truth.json").read_text())


def _sales(records):
    return [(r["bread"], r["qty"]) for r in records]


def true_repairs(set_name):
    return {(shop, day): [s for line in lines for s in _sales(line["records"])]
            for shop, entry in right_answers(set_name).items() for day, lines in entry["broken"].items()}


def whole_values(book, set_name):
    return features.day_values(book, "C", true_repairs(set_name))


def _trusted(book, proofs):
    """Way B, then every reading of the model put in unproven."""
    values = features.day_values(book, "B")
    taken = {}
    for (shop, day), (_, lines) in proofs.items():
        sales, missing = [], []
        for _, row, reading in lines:
            try:
                got = [(r["bread"], int(r["qty"])) for r in reading]
                if any(b not in maker.BREADS for b, _ in got):
                    raise ValueError
                sales += got
            except (KeyError, TypeError, ValueError):
                missing.append(row)
        taken[shop, day] = (sales, missing)
    known = features.day_values(book, "A")
    for (shop, day), (sales, missing) in taken.items():
        unknown = {b for row in missing for b in ([row["bread"]] if row["bread"] else maker.BREADS)}
        for bread in maker.BREADS:
            if bread not in unknown:
                values[shop][bread][day] = known[shop][bread][day] + sum(q for b, q in sales if b == bread)
    return values


def _code_alone(book, proofs):
    """No model: use the damage list's own reading where exactly one meets the closing total."""
    prices, closing = book.prices(), book.closing()
    clean = {}
    for r in book.clean():
        clean.setdefault((r["shop"], r["day"]), []).append((r["bread"], r["qty"], r["cents"]))
    found = {}
    for (shop, day), (_, lines) in proofs.items():
        total, rows = closing[shop, day], clean.get((shop, day), [])
        if total is None:
            continue
        texts = {r["text"] for r in book.raw() if r["shop"] == shop and r["day"] == day
                 and r["line"] not in {row["line"] for _, row, _ in lines}}
        want = (total[0] - len(rows), total[1] - sum(r[1] for r in rows),
                total[2] - sum(r[1] * r[2] for r in rows))
        options = [proof.candidates(day, prices[shop, day], row["text"], texts) for _, row, _ in lines]
        fitting = proof._fitting((prices[shop, day], options), want)
        if fitting is not None and len(fitting) == 1:
            found[shop, day] = list(next(iter(fitting)))
    return found


def score_set(set_name, model):
    book = loader.load(maker.DATA / set_name)
    proofs = run.prove_all(book, set_name)
    truth = right_answers(set_name)
    used, alone = run.repairs(proofs), _code_alone(book, proofs)
    whole = model.shops(book, whole_values(book, set_name))
    ways = {
        "A": features.day_values(book, "A"), "B": features.day_values(book, "B"),
        "C": features.day_values(book, "C", used), "trusted": _trusted(book, proofs),
        "alone": features.day_values(book, "C", alone),
    }
    sold = {s: sum(truth[s]["sold_tomorrow"].values()) for s in book.shops}

    def mean(numbers):
        return sum(numbers) / len(numbers)

    result = {"shops": len(book.shops), "ways": {},
              "whole_to_sold": mean([abs(run.loaves(whole[s]) - sold[s]) for s in book.shops])}
    for way, values in ways.items():
        forecast = model.shops(book, values)
        result["ways"][way] = {
            "off": mean([abs(run.loaves(forecast[s]) - run.loaves(whole[s])) for s in book.shops]),
            "to_sold": mean([abs(run.loaves(forecast[s]) - sold[s]) for s in book.shops]),
        }
    kinds = {k: {"lines": 0, "proven": 0, "open": 0, "wrong": 0, "alone": 0} for k in KIND_NAMES}
    right = true_repairs(set_name)
    for (shop, day), (res, lines) in proofs.items():
        kind_of = {x["line"]: x["kind"] for x in truth[shop]["broken"][day]}
        correct = res.proven and sorted(used[shop, day]) == sorted(right[shop, day])
        for _, row, _ in lines:
            entry = kinds[kind_of[row["line"]]]
            entry["lines"] += 1
            entry["proven" if correct else "wrong" if res.proven else "open"] += 1
            entry["alone"] += (shop, day) in alone
    result["kinds"] = kinds
    result["alone_wrong"] = sum(
        len(proofs[key][1]) for key, sales in alone.items() if sorted(sales) != sorted(right[key]))
    for name in ("lines", "proven", "open", "wrong", "alone"):
        result[name] = sum(k[name] for k in kinds.values())
    return result


def count(model):
    """Both seeds, and the two together (15 shops each, so the mean of the means)."""
    sets = {name: score_set(name, model) for name in SETS}
    one, two = (sets[n] for n in SETS)
    both = {
        "shops": one["shops"] + two["shops"],
        "off": {w: (one["ways"][w]["off"] + two["ways"][w]["off"]) / 2 for w in one["ways"]},
        "lines": one["lines"] + two["lines"],
        "used": one["proven"] + two["proven"] + one["wrong"] + two["wrong"],
        "wrong": one["wrong"] + two["wrong"],
        "alone": one["alone"] + two["alone"],
        "alone_wrong": one["alone_wrong"] + two["alone_wrong"],
    }
    return {"sets": sets, "both": both, "kind_names": KIND_NAMES}
