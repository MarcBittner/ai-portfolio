"""Number of rows and of empty cells."""

from lastgood.read import plural


class Part:
    def __init__(self, header, **_):
        self.empty = [0] * len(header)

    def row(self, n, cells):
        for i, value in enumerate(cells):
            if not value or value.isspace():
                self.empty[i] += 1

    def finish(self, result):
        for col, empty in zip(result["columns"], self.empty):
            col["empty"] = empty


def compare(old, new, pairs):
    found = []
    a, b = old["rows"], new["rows"]
    if a != b:
        found.append((None, f"Rows: {a:,} before, {b:,} now ({abs(b - a):,} {'more' if b > a else 'fewer'})."))
    if new["ragged"] != old["ragged"]:
        verb = "has" if new["ragged"] == 1 else "have"
        found.append((None, f"{plural(new['ragged'], 'row')} {verb} more or fewer cells than the header."))
    for x, y in pairs:
        if x.get("empty", 0) != y.get("empty", 0):
            found.append(
                (y["name"], f'Column "{y["name"]}" has {plural(y["empty"], "empty cell")}, before {x["empty"]:,}.')
            )
    return found
