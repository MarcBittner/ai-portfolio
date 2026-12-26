"""Finds the columns that name the same real thing in each build.

A usable key is never blank, never doubled, and leads to the same thing in the next build. The last part is what a row
number fails: it is unique and always there, but tomorrow it belongs to another line. So the rows behind a key are compared
as well, and a column counts more when two random rows seldom agree on it.
"""
import itertools
import re
from collections import Counter

MAX_PARTS = 3
ALIKE = 0.5
MAX_CHANGED = 20  # objects per build that may look very different before a key is no longer trusted


def clean(value: str) -> str:
    v = value.strip(" ").upper()
    return re.sub(r"^0+(?=[0-9])", "", v) if re.fullmatch(r"[0-9]+", v) else v


def key_of(row: dict, columns) -> str:
    """The readable key. The generated PySpark builds the same text."""
    return "|".join(clean(row[c]).replace("\\", "\\\\").replace("|", "\\|") for c in columns)


def weights(columns: list[str], builds: list) -> dict[str, float]:
    out = {}
    for c in columns:
        values = Counter(clean(r[c]) for _, b in builds for r in b)
        n = sum(values.values())
        out[c] = 1 - sum((k / n) ** 2 for k in values.values())
    return out


class Cells:
    """The builds with each cell cleaned once, because the search compares them many thousand times."""

    def __init__(self, columns: list[str], builds: list):
        self.columns, self.times = columns, [t for t, _ in builds]
        self.rows = [[tuple(clean(r[c]) for c in columns) for r in rows] for _, rows in builds]
        by_column = weights(columns, builds)
        self.weight = [by_column[c] for c in columns]
        self.total = sum(self.weight)
        self.chance = sum(w * (1 - w) for w in self.weight) / self.total if self.total else 0

    def unique(self, at: tuple) -> bool:
        return all(len({tuple(r[i] for i in at) for r in rows}) == len(rows) for rows in self.rows)


def judge(names: list[str], keys: list[list], cells: Cells) -> dict:
    """keys holds the key of each row, build by build. The score is how much of each object's content is found again under
    the same key one build later: a key that drops an object loses all of it, a changed column loses that part."""
    out = {"columns": names, "ok": False, "kept": 0.0, "score": 0.0, "why": ""}
    for t, ks in zip(cells.times, keys):
        blank = sum(not all(k) for k in ks)
        if blank:
            return out | {"why": f"Blank on {blank} {'object' if blank == 1 else 'objects'} in the build of {t:%d %b %H:%M}."}
        twice = [k for k, n in Counter(ks).items() if n > 1]
        if twice:
            return out | {"why": f"{len(twice)} {'key stands' if len(twice) == 1 else 'keys stand'} for more than one object in the "
                                 f"build of {t:%d %b %H:%M}, for example {' / '.join(twice[0])}."}
    pairs = list(enumerate(cells.weight))
    old = found = 0
    content = 0.0
    for n in range(len(keys) - 1):
        after = dict(zip(keys[n + 1], cells.rows[n + 1]))
        old += len(keys[n])
        for k, a in zip(keys[n], cells.rows[n]):
            b = after.get(k)
            if b is not None:
                found += 1
                agree = sum(w for i, w in pairs if a[i] == b[i]) / cells.total if cells.total else 1
                content += max(0.0, (agree - cells.chance) / (1 - cells.chance))
    out["kept"] = found / old if old else 0
    out["score"] = content / old if old else 0
    if not found or content / found < ALIKE:
        return out | {"why": "Most objects it finds again in the next build look like other objects."}
    return out | {"ok": True}


def steady(keys: list[list], cells: Cells) -> bool:
    """No object looks more like another row of the next build than like the row under its own key."""
    alike = lambda a, b: sum(w for x, y, w in zip(a, b, cells.weight) if x == y) / cells.total
    line = cells.chance + ALIKE * (1 - cells.chance)
    for n in range(len(keys) - 1):
        after = dict(zip(keys[n + 1], cells.rows[n + 1]))
        changed = [(k, a, alike(a, after[k])) for k, a in zip(keys[n], cells.rows[n]) if k in after]
        changed = [c for c in changed if c[2] < line]
        if len(changed) > MAX_CHANGED or any(own <= cells.chance or any(alike(a, b) > own for b in cells.rows[n + 1]) for _, a, own in changed):
            return False
    return True


def identity_index(columns, builds: list) -> list[dict]:
    return [{key_of(r, columns): r for r in rows} for _, rows in builds]


def against(found: dict, of, truth: list[str], builds: list) -> dict:
    """Checks a key against the best one: does it lead to the same line in the next build, and does it keep the lines?"""
    if not found["ok"] and not found["kept"]:
        return found
    seen = moved = lost = 0
    for (_, a), (_, b) in itertools.pairwise(builds):
        after = {of(r): key_of(r, truth) for r in b}
        there = set(after.values())
        for r in a:
            line = key_of(r, truth)
            if line in there:
                seen += 1
                moved += of(r) in after and after[of(r)] != line
                lost += of(r) not in after
    if moved:
        return found | {"ok": False, "why": f"Leads to another object after a build, {moved} of {seen} times."}
    if lost:
        return found | {"ok": False, "why": f"Changes for an object that is still there, {lost} of {seen} times."}
    return found | {"ok": True, "why": ""}


def search(columns: list[str], old_key: str, builds: list) -> dict:
    cells = Cells(columns, builds)
    good, tried = [], 0
    for size in range(1, MAX_PARTS + 1):
        for at in itertools.combinations(range(len(columns)), size):
            tried += 1
            # More columns can only lose objects, so a set that contains a good key never beats it.
            if any(set(g) <= set(at) for g, _ in good) or not cells.unique(at):
                continue
            found = judge([columns[i] for i in at], [[tuple(r[i] for i in at) for r in rows] for rows in cells.rows], cells)
            if found["ok"]:
                good.append((at, found))
    best = max((f for _, f in good), key=lambda f: (round(f["score"], 9), -len(f["columns"])), default=None)
    old_keys = [[(r[old_key],) for r in rows] for _, rows in builds]
    old = judge([old_key], old_keys, cells)
    # A key that keeps more than any set of columns, and never jumps to a different-looking object, is right already.
    if old["ok"] and cells.total and round(old["score"], 9) > (round(best["score"], 9) if best else 0) and steady(old_keys, cells):
        return {"best": None, "old": old, "tried": tried, "truth": [old_key]}
    if best:
        old = against(old, lambda r: r[old_key], best["columns"], builds)
    return {"best": best, "old": old, "tried": tried, "truth": best["columns"] if best else None}


def judge_one(columns: list[str], builds: list, all_columns: list[str], truth: list[str] | None) -> dict:
    cells = Cells(all_columns, builds)
    at = [all_columns.index(c) for c in columns]
    out = judge(list(columns), [[tuple(r[i] for i in at) for r in rows] for rows in cells.rows], cells)
    return against(out, lambda r: key_of(r, columns), truth, builds) if truth else out
