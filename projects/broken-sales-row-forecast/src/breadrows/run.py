"""One run: load, hold, prove, build the model's rows, forecast."""

import json

from breadrows import features, forest, loader, maker, proof

WAYS = ("A", "B", "C")


def answers(set_name, shop):
    """The stored model answer for one shop: {line number: sales or "cannot read"}."""
    path = maker.DATA / "answers" / set_name / f"{maker.slug(shop)}.txt"
    if not path.exists():
        return {}
    text = path.read_text()
    try:
        found = json.loads(text[text.index("{"): text.rindex("}") + 1])
    except ValueError:
        return {}
    return found if isinstance(found, dict) else {}


def numbered(held):
    """Held lines of one shop with the number the prompt gave them."""
    return [(str(n), row) for n, row in enumerate(held, 1)]


def prove_all(book, set_name):
    """(shop, day) -> (proof result, [(number, held row, the model's reading)])."""
    prices, closing = book.prices(), book.closing()
    clean, texts = {}, {}
    for r in book.clean():
        clean.setdefault((r["shop"], r["day"]), []).append((r["bread"], r["qty"], r["cents"]))
    for r in book.raw():
        texts.setdefault((r["shop"], r["day"]), []).append((r["line"], r["text"]))
    held = {}
    for r in book.held():
        held.setdefault(r["shop"], []).append(r)
    days = {}
    for shop, rows in held.items():
        said = answers(set_name, shop)
        for number, row in numbered(rows):
            days.setdefault((shop, row["day"]), []).append((number, row, said.get(number, "cannot read")))
    out = {}
    for key, lines in days.items():
        held_numbers = {row["line"] for _, row, _ in lines}
        clean_texts = {t for n, t in texts[key] if n not in held_numbers}
        result = proof.prove(key[1], prices[key], clean.get(key, []), [row["text"] for _, row, _ in lines],
                             closing[key], [reading for _, _, reading in lines], clean_texts)
        out[key] = (result, lines)
    return out


def repairs(proofs):
    return {key: [sale for line in result.records for sale in line]
            for key, (result, _) in proofs.items() if result.proven}


class Model:
    def __init__(self):
        self.forest = forest.Forest.load(maker.DATA / "model.json")

    def shops(self, book, values):
        """{shop: {bread: expected loaves tomorrow}}"""
        return {shop: {bread: max(0.0, self.forest.predict(row))
                       for bread, row in features.tonight(values[shop], book.offers[shop]).items()}
                for shop in book.shops}


def loaves(by_bread):
    return round(sum(by_bread.values()))


class Page:
    def __init__(self, set_name="page"):
        self.set_name = set_name
        self.model = Model()

    def forecast(self, way):
        book = loader.load(maker.DATA / self.set_name)
        proofs = prove_all(book, self.set_name)
        values = features.day_values(book, way, repairs(proofs))
        forecast = self.model.shops(book, values)
        recent = [d.isoformat() for d in maker.days(maker.UPDATE, maker.TODAY)]
        troubled = sorted({r["shop"] for r in book.held()}, key=book.shops.index)
        proven = set(repairs(proofs)) if way == "C" else set()
        held_days = {(r["shop"], r["day"]) for r in book.held()} - proven
        shops = {s: {"loaves": loaves(forecast[s]),
                     "complete_days": sum((s, d) not in held_days for d in recent),
                     "days": len(recent)}
                 for s in book.shops}
        return {"way": way, "for_day": maker.TOMORROW.isoformat(), "total": sum(
            s["loaves"] for s in shops.values()), "shops": shops, "troubled": troubled,
            "lines": {shop: _lines(shop, proofs, way) for shop in troubled}}

    def whole(self):
        """Forecast from the files as they would be with nothing broken (scoring only)."""
        from breadrows import score

        book = loader.load(maker.DATA / self.set_name)
        return {s: loaves(b) for s, b in self.model.shops(book, score.whole_values(book, self.set_name)).items()}


def _said(reading):
    if not isinstance(reading, list):
        return "Cannot read."
    if not reading:
        return "No sale of its own."
    try:
        return "; ".join(f"{r['qty']} {r['bread']} at {r['price']}, {r['hour']} h" for r in reading) + "."
    except (KeyError, TypeError):
        return "Cannot read."


def _lines(shop, proofs, way):
    out = []
    for (name, day), (result, lines) in sorted(proofs.items()):
        if name != shop:
            continue
        for _, row, reading in lines:
            out.append({"day": day, "text": row["text"], "held": row["reason"], "read": _said(reading),
                        "proven": result.proven, "proof": result.reason,
                        "used": way == "C" and result.proven})
    return out
