"""Look for the unwritten rule behind typed-over cells: a condition people followed and what they typed when it held."""
from itertools import combinations, pairwise

from .formula import number
from .table import OPS, Rule, apply, near

MIN_CASES = 3
MAX_VALUES = 40
# Bounds that keep a large, messy sheet inside the memory and time of a small server.
LIMITS, PAIRED, EFFECTS, MEASURED = 5, 60, 12, 20


def round_between(low, high):
    """The roundest number above low and up to high: where a person would put the limit."""
    if high <= low:
        return high
    for power in range(9, -7, -1):
        for unit in (5 * 10.0 ** power, 10.0 ** power):
            x = (high + 1e-12 * abs(high)) // unit * unit
            if low < x <= high * (1 + 1e-12) if high > 0 else low < x <= high:
                x = round(x, 6)
                return int(x) if float(x).is_integer() else x
    return high


def _effects(cases):
    """What was typed, as a fixed value, a factor or an amount on top. cases: row -> (typed, app)."""
    out = {}
    fixed = {}
    for r, (typed, _) in cases.items():
        fixed.setdefault(typed, set()).add(r)
    for value, rows in fixed.items():
        if len(rows) >= MIN_CASES and value not in (None, ""):
            out[("set", value)] = rows
    numbers = {r: (t, a) for r, (t, a) in cases.items()
               if isinstance(t, (int, float)) and isinstance(a, (int, float)) and not isinstance(t, bool) and a}
    for kind, guess in (("times", lambda t, a: round(t / a, 2)), ("plus", lambda t, a: round(t - a, 0))):
        for value in {guess(t, a) for t, a in numbers.values()}:
            if value in (0, 1) or kind == "times" and value <= 0:
                continue
            value = int(value) if float(value).is_integer() else value
            rows = {r for r, (t, a) in numbers.items() if near(t, a * value if kind == "times" else a + value)}
            if len(rows) >= MIN_CASES:
                out[(kind, value)] = rows
    return out


def _columns(table, target):
    """Each usable column once: its rows by word or fixed number, and its rows in order of size."""
    out = []
    for title in table.usable(target):
        cells = [table.kept(title, r) for r in table.rows]
        groups = {}
        for i, v in enumerate(cells):
            if v not in (None, ""):
                groups.setdefault(v.strip().lower() if isinstance(v, str) else v, [v, 0])[1] |= 1 << i
        order = sorted((v, i) for i, v in enumerate(cells) if isinstance(v, (int, float)) and not isinstance(v, bool))
        filled = sum(v not in (None, "") for v in cells)
        is_text = len(order) < 0.5 * filled
        # Nobody has a habit about a margin of exactly 0.231; "is" is for words and for a few fixed input numbers.
        allowed = MAX_VALUES if is_text else 0 if title in table.model else 12
        out.append((title, list(groups.values()) if len(groups) <= allowed else [],
                    [] if is_text or len(groups) < 6 else order))
    return out


def _conditions(columns, good, bad):
    """The simple conditions that best tell the good rows from the bad ones, with their rows as bits."""
    out = []
    for title, groups, order in columns:
        out += [((title, "is", v), bits) for v, bits in groups if (bits & good).bit_count() >= MIN_CASES]
        # One walk from small to large counts both sides of every possible limit.
        walk, below_good, below_bad = [], 0, 0
        all_good, all_bad = good.bit_count(), bad.bit_count()
        for (low, i), (high, j) in pairwise(order):
            below_good += good >> i & 1
            below_bad += bad >> i & 1
            if low < high and (good >> i & 1) != (good >> j & 1):
                walk.append(("below", low, high, below_good, below_bad))
                walk.append(("from", low, high, all_good - below_good, all_bad - below_bad))
        for op in ("from", "below"):
            best = sorted((w for w in walk if w[0] == op and w[3] >= MIN_CASES), key=lambda w: 1.5 * w[4] - w[3])
            for _, low, high, _, _ in best[:LIMITS]:
                bits = sum(1 << i for v, i in order if (v >= high if op == "from" else v <= low))
                out.append(((title, op, round_between(low, high)), bits))
    out.sort(key=lambda c: 1.5 * (c[1] & bad).bit_count() - (c[1] & good).bit_count())
    return out[:PAIRED]


def _cost(when):
    """Extra conditions must earn their place: any odd case can be fenced off by one more number."""
    return sum(1.5 if op == "is" else 3 for _, op, _ in when) - 1.5


def _digits(when):
    """People set limits at round numbers, so of two that fit equally the rounder one goes first."""
    return sum(len(f"{v:g}".replace(".", "").strip("-0")) for _, op, v in when if op != "is")


def suggest(table, rules, limit=6):
    """Rules that would bring the app closer to what people kept, best first, each measured by a full replay."""
    now = table.replay(rules)
    place_of = {r: i for i, r in enumerate(table.rows)}

    def bits_of(rows):
        return sum(1 << place_of[r] for r in rows)
    found, twins = {}, {}
    for target in table.model:
        cases = {w["row"]: (g["kept"], table.base[target][w["row"]])
                 for w in now["wrong"] for g in w["gaps"] if g["column"] == target}
        if len(cases) < MIN_CASES:
            continue
        columns = _columns(table, target)
        settled = set().union(*(table.hits(r) for r in rules if r.target == target)) - set(cases)
        effects = sorted(_effects(cases).items(), key=lambda e: (-len(e[1]), str(e[0])))[:EFFECTS]
        for (effect, value), rows in effects:
            as_is = Rule(target, (), effect, value)
            plain = {r for r in table.rows if near(table.kept(target, r), apply(as_is, table.base[target][r]))}
            good, bad = bits_of(rows), bits_of(set(table.rows) - rows - settled - plain)
            single = _conditions(columns, good, bad)
            tries = [((c,), bits) for c, bits in single]
            tries += [((c, d), x & y) for (c, x), (d, y) in combinations(single, 2) if c[0] != d[0]]
            scored = []
            for when, hits in tries:
                n, against = (hits & good).bit_count(), (hits & bad).bit_count()
                # Two conditions can be combined in thousands of ways, so chance finds three rows easily.
                if n >= MIN_CASES * len(when) and n > 2 * against:
                    scored.append((n - 1.5 * against - _cost(when), -_digits(when), str(when), when, hits & good, against))
            scored.sort(key=lambda s: s[:3], reverse=True)
            for score, _, _, when, hits, against in scored[:3]:
                rule = Rule(target, when, effect, value)
                found[rule] = score
                # Other columns may tell the same cases apart just as well. Then only a person knows which one is meant.
                twins[rule] = [Rule(target, w, effect, value) for s, _, _, w, h, b in scored
                               if s == score and h == hits and b == against and w[0][0] != when[0][0]][:2]
    best = sorted(found, key=lambda r: (-found[r], str(r)))[:MEASURED]
    measured = [m for m in (measure(table, rules, r, now) for r in best) if len(m["fixes"]) > 2 * len(m["breaks"])]
    out, seen = [], []
    for m in sorted(measured, key=lambda m: (-(len(m["fixes"]) - 1.5 * len(m["breaks"]) - _cost(m["rule"].when)),
                                             _digits(m["rule"].when), str(m["rule"]))):
        fixes = set(m["fixes"])
        if any(len(fixes & old) > 0.5 * len(fixes) for old in seen):
            continue
        seen.append(fixes)
        out.append({**m, "twins": twins[m["rule"]]})
    return out[:limit]


def place(table, rules, rule):
    """Put a new rule where the replay comes out best. Without a difference it goes last, or above a wider rule."""
    same_column = [(i, r) for i, r in enumerate(rules) if r.target == rule.target]
    wider = [i for i, r in same_column if set(r.when) < set(rule.when)]
    start = min(wider, default=len(rules))
    meets = any(table.hits(rule) & table.hits(r) for _, r in same_column)
    best = None
    for at in [start, *(range(len(rules), -1, -1) if meets else [])]:
        new = [*rules[:at], rule, *rules[at:]]
        right = table.replay(new)["right"]
        if best is None or right > best["right"]:
            best = {"right": right, "at": at, "rules": new}
    return best


def answers(first, second):
    """What a person can answer when two rules meet for the first time, as a rule for exactly that case."""
    when = (*first.when, *(w for w in second.when if w not in first.when))
    out = [("The second rule wins", Rule(first.target, when, second.effect, second.value))]
    if first.effect == second.effect == "times":
        out.insert(0, ("Both count", Rule(first.target, when, "times", round(first.value * second.value, 6))))
    elif first.effect == second.effect == "plus":
        out.insert(0, ("Both count", Rule(first.target, when, "plus", first.value + second.value)))
    return out


def measure(table, rules, rule, now=None):
    now = now or table.replay(rules)
    placed = place(table, rules, rule)
    after = table.replay(placed["rules"])
    old_wrong, new_wrong = {w["row"] for w in now["wrong"]}, {w["row"] for w in after["wrong"]}
    # A case that stays wrong although the rule applies speaks against the rule as much as one it breaks.
    against = sorted(r for r in table.hits(rule) & new_wrong
                     if any(g["column"] == rule.target for w in after["wrong"] if w["row"] == r for g in w["gaps"]))
    return {"rule": rule, "at": placed["at"], "fixes": sorted(old_wrong - new_wrong),
            "breaks": sorted(new_wrong - old_wrong), "against": against, "gap": gap(table, rule)}


def gap(table, rule):
    """For a limit found in the data: the two cases on either side. The history cannot say more than that."""
    for title, op, value in rule.when:
        if op != "is":
            nums = [v for r in table.rows
                    if isinstance(v := table.sheet.values.get((table.letters[title], r)), (int, float))]
            under, over = [n for n in nums if n < value], [n for n in nums if n >= value]
            if under and over:
                return {"column": title, "under": max(under), "over": min(over)}
    return None


def words(rule):
    """The rule as a sentence a user of the sheet can confirm or deny."""
    when = " and ".join(f"{t} {OPS[op]} {show(v)}" for t, op, v in rule.when)
    if rule.effect == "set":
        then = f"{rule.target} is {show(rule.value)}"
    elif rule.effect == "times":
        change = round((rule.value - 1) * 100, 2)
        then = f"{rule.target} is {abs(change):g}% {'higher' if change > 0 else 'lower'} than the formula"
    else:
        then = f"{rule.target} is {show(abs(rule.value))} {'higher' if number(rule.value) > 0 else 'lower'} than the formula"
    return f"When {when}, {then}"


def show(v):
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    return f"{v:,.6g}" if isinstance(v, float) else f"{v:,}" if isinstance(v, int) else str(v)
