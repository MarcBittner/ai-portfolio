"""A short decision list learned from past decisions: a small tree, at most six lines."""

import math
from collections import Counter
from itertools import pairwise

FEATURES = {"value_usd": "value", "category": "category", "quantity": "quantity", "age_years": "age",
            "powers_on": "powers on"}
UNITS = {"value_usd": " dollars", "age_years": " years", "quantity": ""}
MAX_LINES = 6
MIN_LEAF = 5
# A split that repeats fewer than this many extra decisions is chasing slips.
MIN_GAIN = 3


def common(rows):
    return Counter(r["decision"] for r in rows).most_common(1)[0][0]


def wrong_if_one_answer(rows):
    return len(rows) - max(Counter(r["decision"] for r in rows).values())


def roundest(low, high):
    """The roundest number t with low <= t < high, so that "over t" separates the two."""
    for step in (10000, 5000, 1000, 500, 100, 50, 10, 5, 1):
        t = math.ceil(low / step) * step
        if t < high:
            return t
    return low


def holds(condition, row):
    feature, op, value = condition
    x = row[feature]
    if op == ">":
        return x > value
    if op == "<=":
        return x <= value
    return (x == value) is (op == "==")


def impurity(rows):
    n = len(rows)
    return n - sum(c * c for c in Counter(r["decision"] for r in rows).values()) / n


def best_split(rows):
    best = None
    before = impurity(rows)
    for feature in FEATURES:
        if feature not in rows[0]:
            continue
        values = sorted({r[feature] for r in rows})
        if isinstance(values[0], str):
            tests = [((feature, "==", v), (feature, "!=", v)) for v in values]
        else:
            cuts = [roundest(a, b) for a, b in pairwise(values)]
            tests = [((feature, ">", t), (feature, "<=", t)) for t in cuts]
        for yes, no in tests:
            left = [r for r in rows if holds(yes, r)]
            right = [r for r in rows if not holds(yes, r)]
            if len(left) < MIN_LEAF or len(right) < MIN_LEAF:
                continue
            gain = before - impurity(left) - impurity(right)
            if gain > 1e-9 and (best is None or gain > best[0] + 1e-9):
                best = (gain, yes, left, no, right)
    return best


def leaves_of(node):
    if not node.get("children"):
        return [node]
    return [leaf for child in node["children"] for leaf in leaves_of(child)]


def prune(node):
    if not node.get("children"):
        return
    for child in node["children"]:
        prune(child)
    below = sum(wrong_if_one_answer(leaf["rows"]) for leaf in leaves_of(node))
    answers = {common(leaf["rows"]) for leaf in leaves_of(node)}
    if len(answers) == 1 or wrong_if_one_answer(node["rows"]) - below < MIN_GAIN:
        del node["children"]


def fit(rows):
    root = {"conditions": [], "rows": rows}
    leaves = [(root, best_split(rows))]
    while len(leaves) < MAX_LINES:
        open_leaves = [(leaf, split) for leaf, split in leaves if split]
        if not open_leaves:
            break
        leaf, split = max(open_leaves, key=lambda pair: pair[1][0])
        _, yes, left, no, right = split
        leaf["children"] = [{"conditions": leaf["conditions"] + [yes], "rows": left},
                            {"conditions": leaf["conditions"] + [no], "rows": right}]
        leaves = [p for p in leaves if p[0] is not leaf] + [(c, best_split(c["rows"])) for c in leaf["children"]]
    prune(root)
    kept = leaves_of(root)
    weight = Counter()
    for leaf in kept:
        weight[common(leaf["rows"])] += len(leaf["rows"])
    default = weight.most_common(1)[0][0]
    lines = [(leaf["conditions"], common(leaf["rows"])) for leaf in kept if common(leaf["rows"]) != default]
    return Rule(lines, default)


def describe(conditions):
    parts = []
    for feature, label in FEATURES.items():
        mine = [c for c in conditions if c[0] == feature]
        if not mine:
            continue
        equal = [v for _, op, v in mine if op == "=="]
        unequal = [v for _, op, v in mine if op == "!="]
        over = [v for _, op, v in mine if op == ">"]
        upto = [v for _, op, v in mine if op == "<="]
        unit = UNITS.get(feature, "")
        if equal:
            parts.append(f"{label} is {equal[0]}")
        elif unequal:
            parts.append(f"{label} is not {' or '.join(unequal)}")
        elif over and upto:
            parts.append(f"{label} over {max(over):,} and up to {min(upto):,}{unit}")
        elif over:
            parts.append(f"{label} over {max(over):,}{unit}")
        else:
            parts.append(f"{label} {min(upto):,}{unit} or less")
    text = " and ".join(parts)
    return text[:1].upper() + text[1:]


class Rule:
    def __init__(self, lines, default):
        self.branches = lines
        self.default = default

    def line_of(self, row):
        """Index of the line that decides a row; len(branches) is the Else line."""
        for i, (conditions, _) in enumerate(self.branches):
            if all(holds(c, row) for c in conditions):
                return i
        return len(self.branches)

    def predict(self, row):
        i = self.line_of(row)
        return self.branches[i][1] if i < len(self.branches) else self.default

    def wrong(self, rows):
        return sum(self.predict(r) != r["decision"] for r in rows)

    def lines(self):
        return [f"{describe(c)}: {d}." for c, d in self.branches] + [f"Else: {self.default}."]
