"""A field picker: an averaged perceptron that ranks the amounts and dates found in a document."""
import re
from functools import lru_cache

from . import data

PATTERNS = {"money": re.compile(r"\$[\d,]+"), "date": re.compile(rf"(?:{'|'.join(data.MONTHS)}) \d{{1,2}}, \d{{4}}")}
EPOCHS = 8
TRAIN = data.batch("train", "AB", 4)
INCOMING = data.batch("new", "C", 3)
GOLDEN = data.batch("golden", "ABC", 5)
BY_ID = {d["id"]: d for d in INCOMING}


def candidates(text, type_):
    out, prev = [], []
    for line_no, line in enumerate(text.split("\n")):
        for m in PATTERNS[type_].finditer(line):
            out.append({"value": m.group(), "line": line_no, "before": line[:m.start()], "prev": prev})
        prev = [w.lower() for w in re.findall(r"[A-Za-z0-9-]+", line)]
    return out


def features(cands, i):
    c = cands[i]
    words = [w.lower() for w in re.findall(r"[A-Za-z0-9-]+", c["before"])]
    out = [f"w:{w}" for w in words] + [f"b:{a} {b}" for a, b in zip(words, words[1:], strict=False)]
    out += [f"p:{w}" for w in c["prev"] if not w.isdigit()]
    out += [f"rank:{i}", f"fromend:{len(cands) - 1 - i}"]
    return out


def score(weights, feats):
    return sum(weights.get(f, 0.0) for f in feats)


def rank(weights, cands):
    return sorted(range(len(cands)), key=lambda i: (-score(weights, features(cands, i)), i))


def train(examples):
    """examples: (document, field, type, right value). Returns {kind.field: weights}."""
    model = {}
    by_field = {}
    for doc, field, type_, value in examples:
        cands = candidates(doc["text"], type_)
        gold = next(i for i, c in enumerate(cands) if c["value"] == value)
        by_field.setdefault(f"{doc['kind']}.{field}", []).append((cands, gold))
    for key, rows in by_field.items():
        w, total, step = {}, {}, 1
        for _ in range(EPOCHS):
            for cands, gold in rows:
                guess = rank(w, cands)[0]
                if guess != gold:
                    for sign, i in ((1.0, gold), (-1.0, guess)):
                        for f in features(cands, i):
                            w[f] = w.get(f, 0.0) + sign
                            total[f] = total.get(f, 0.0) + sign * step
                step += 1
        model[key] = {f: w[f] - total[f] / step for f in w}
    return model


def labelled(docs):
    return [(d, f, t, d["truth"][f]) for d in docs for f, _, t in data.FIELDS[d["kind"]]]


def predict(model, doc, field, type_):
    cands = candidates(doc["text"], type_)
    weights = model.get(f"{doc['kind']}.{field}", {})
    order = rank(weights, cands)
    top = score(weights, features(cands, order[0]))
    second = score(weights, features(cands, order[1])) if len(order) > 1 else top - 10
    return order[0], cands, round(top - second, 2)


def evaluate(model, docs):
    fields, admins, misses = {}, {}, []
    for doc in docs:
        for field, label, type_ in data.FIELDS[doc["kind"]]:
            i, cands, _ = predict(model, doc, field, type_)
            ok = cands[i]["value"] == doc["truth"][field]
            for table, key in ((fields, f"{doc['kind']}.{field}"), (admins, doc["admin"])):
                right, n = table.get(key, (0, 0))
                table[key] = (right + ok, n + 1)
            if not ok:
                misses.append({"doc": doc["id"], "field": label, "got": cands[i]["value"], "want": doc["truth"][field]})
    right = sum(v[0] for v in fields.values())
    n = sum(v[1] for v in fields.values())
    return {"right": right, "n": n, "fields": fields, "admins": admins, "misses": misses}


@lru_cache(maxsize=1)
def current():
    model = train(labelled(TRAIN))
    return model, evaluate(model, GOLDEN)


def queue(model):
    """Every field of the incoming documents, least certain first."""
    items = []
    for doc in INCOMING:
        for field, label, type_ in data.FIELDS[doc["kind"]]:
            i, cands, margin = predict(model, doc, field, type_)
            items.append({"doc": doc["id"], "field": field, "label": label, "picked": i, "margin": margin,
                          "choices": [{"value": c["value"], "line": c["line"]} for c in cands]})
    return sorted(items, key=lambda x: (x["margin"], x["doc"], x["field"]))


def gate(corrections):
    """corrections: (document id, field, chosen choice). Retrains and compares both models on the golden set."""
    extra, seen = [], set()
    for doc_id, field, choice in corrections:
        doc = BY_ID.get(doc_id)
        type_ = next((t for f, _, t in data.FIELDS[doc["kind"]] if f == field), None) if doc else None
        if type_ is None:
            raise ValueError("unknown document or field")
        cands = candidates(doc["text"], type_)
        if not 0 <= choice < len(cands):
            raise ValueError("no such choice in this document")
        if (doc_id, field) in seen:
            raise ValueError("the same field was sent twice")
        seen.add((doc_id, field))
        extra.append((doc, field, type_, cands[choice]["value"]))
    base_model, base = current()
    model = train(labelled(TRAIN) + extra) if extra else base_model
    new = evaluate(model, GOLDEN) if extra else base
    worse = [k for k, v in new["fields"].items() if v[0] < base["fields"][k][0]]
    if worse:
        verdict, why = "HOLD", f"{len(worse)} field(s) got worse on the test documents."
    elif new["right"] > base["right"]:
        verdict, why = "SHIP", "Accuracy went up and no field got worse."
    else:
        verdict, why = "HOLD", "Nothing got better, so there is no reason to replace the model in use."
    return {"verdict": verdict, "why": why, "worse": worse, "current": base, "candidate": new, "corrections": len(extra), "queue": queue(model)}
