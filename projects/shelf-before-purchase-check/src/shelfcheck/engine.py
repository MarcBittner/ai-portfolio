"""Turn three lists into pieces, join lines, ask about the doubtful ones and say what the purchase can spare.

Nothing is stored: every call starts from the lists and the visitor's answers.
"""
import csv
import itertools
import math
import sqlite3
import statistics
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

from .read import KIND_NAMES, PROPERTIES, PROPERTY_NAMES, differ, in_words, read, valid_barcode

HERE = Path(__file__).parent
FIRMS = {"ours": "Our firm", "b": "Firm B", "c": "Firm C"}
PIECE_UNITS = {"EA", "PC"}
USUAL_SIZES = (1, 5, 10, 20, 25, 50, 100, 200, 500)
PRICE_RATIO = 4      # a price per piece this many times another one points at a wrong case size
TELLING_SHARE = 0.3  # a property that this share of a kind's lines name is one that tells versions apart
MAX_SCENARIOS = 20000
MAX_SUBSET_LINES = 6
MOST_UNSAID = 2      # more silent properties than this and two lines only share a name
BEST = 2            # each line asks about its two nearest per firm, set on the first half
OPEN = "open"  # not answered: joins nothing and rules nothing out


def load(folder: Path = HERE / "data"):
    def table(name):
        with open(folder / f"{name}.csv", newline="") as f:
            return list(csv.DictReader(f))

    return {firm: table(f"list_{firm}") for firm in FIRMS}, table("relabel")


@lru_cache
def sql(name: str) -> str:
    return (HERE / "sql" / f"{name}.sql").read_text()


def case_size(unit: str, column: str, written: int | None):
    """(size, candidates): one sure size, or None with the sizes that contradict each other (or none at all)."""
    unit = unit.strip().upper()
    if unit in PIECE_UNITS:
        return 1, []
    head, _, tail = unit.partition("/")
    tail = tail or head.lstrip("CSBX")
    seen = {int(v) for v in (tail, column.strip(), written) if str(v or "").isdigit() and int(v) > 0}
    return (seen.pop(), []) if len(seen) == 1 else (None, sorted(seen))


def take_in(lists: dict, relabel) -> list[dict]:
    old = {(r["firm"], r["new_barcode"]): r["old_barcode"] for r in relabel}
    lines = []
    for firm in FIRMS:
        for row in lists.get(firm, ()):
            got = read(row["description"])
            printed = row["barcode"].strip()
            printed = printed if valid_barcode(printed) else ""
            was = old.get((firm, printed))
            size, candidates = case_size(row["unit"], row["pack_size"], got.pop("pack", None))
            extra, kind = got.pop("extra"), got.pop("kind", None)
            lines.append({
                "line": len(lines), "firm": firm, "part_number": row["part_number"], "row": row,
                "kind": kind, "props": got, "extra": extra, "code": was or printed, "was": was, "printed": printed,
                "size": size, "candidates": candidates if len(candidates) > 1 else [], "why_size": "sources",
                "price_cents": round(float(row["price"]) * 100), "on_shelf": int(row["on_shelf"]),
                "used": int(row["used_13_weeks"]), "sold": int(row["sold_last_month"]),
            })
    return lines


def conflicts(x: dict, y: dict) -> list[str]:
    out = ["kind"] if x["kind"] and y["kind"] and x["kind"] != y["kind"] else []
    return out + [p for p in PROPERTIES
                  if p in x["props"] and p in y["props"] and differ(p, x["props"][p], y["props"][p])]


def telling_properties(lines) -> dict:
    by_kind = defaultdict(list)
    for x in lines:
        by_kind[x["kind"]].append(x)
    return {kind: {p for p in PROPERTIES if sum(p in x["props"] for x in group) >= TELLING_SHARE * len(group)}
            for kind, group in by_kind.items()}


def unsaid(x, y, telling) -> list[str]:
    """Properties that stop two lines from being joined on their descriptions alone."""
    out = [p for p in PROPERTIES if (p in x["props"]) != (p in y["props"])]
    out += [p for p in sorted(telling.get(x["kind"], ())) if p not in x["props"] and p not in y["props"]]
    return out + (["extra"] if x["extra"] != y["extra"] else [])


def components(nodes, pairs) -> list[list]:
    parent = {n: n for n in nodes}

    def find(n):
        while parent[n] != n:
            parent[n] = parent[parent[n]]
            n = parent[n]
        return n

    for a, b in pairs:
        parent[find(a)] = find(b)
    out = defaultdict(list)
    for n in nodes:
        out[find(n)].append(n)
    return list(out.values())


def consistent(lines, members) -> bool:
    """No property differs and no firm has two numbers in it."""
    return (len({lines[i]["firm"] for i in members}) == len(members)
            and not any(conflicts(lines[a], lines[b]) for a, b in itertools.combinations(members, 2)))


def snap(size: float) -> int:
    return min(USUAL_SIZES, key=lambda s: abs(math.log(s / max(size, 0.01))))


def model(lists: dict, relabel=()) -> dict:
    """Everything that follows from the lists alone: lines, sure links and questions. Answers change none of it."""
    lines = take_in(lists, relabel)
    telling = telling_properties(lines)
    by_code, by_kind = defaultdict(list), defaultdict(list)
    for x in lines:
        if x["code"]:
            by_code[x["code"]].append(x["line"])
        if x["kind"]:
            by_kind[x["kind"]].append(x["line"])
    proof, sure, maybe, faults = set(), [], [], []
    for group in by_code.values():
        proof |= {(a, b) for a, b in itertools.combinations(sorted(group), 2) if lines[a]["firm"] != lines[b]["firm"]}
    for a, b in sorted(proof):
        (faults if conflicts(lines[a], lines[b]) else sure).append((a, b))
    for group in by_kind.values():
        for a, b in itertools.combinations(group, 2):
            x, y = lines[a], lines[b]
            if x["firm"] == y["firm"] or (a, b) in proof or conflicts(x, y):
                continue
            (maybe if unsaid(x, y, telling) else sure).append((a, b))

    # Not the pairs with a difference: a barcode copied to another product says nothing about its case.
    price_questions(lines, sure + maybe)

    clusters, knots = [], []
    for members in components(range(len(lines)), sure):
        if consistent(lines, members):
            clusters.append(members)
        else:
            knots.append(members)
            clusters += [[i] for i in members]
    knotted = {i for knot in knots for i in knot}
    links = [(a, b) for members in clusters if len(members) > 1 for a, b in sure if a in members]
    of = {i: n for n, members in enumerate(clusters) for i in members}

    questions = {}

    def label(i):
        return f"{lines[i]['firm']}/{lines[i]['part_number']}"

    def ask(kind, pair_lines, options, joins=None, cross=()):
        key = f"{kind}:" + "|".join(sorted(map(label, pair_lines)))
        questions[key] = {"key": key, "type": kind, "lines": pair_lines, "options": options,
                          "joins": joins or {}, "cross": list(cross)}

    asked = {}
    for kind, pairs in (("barcode", faults), ("pair", closest(lines, maybe, telling))):
        for a, b in pairs:
            if a in knotted or b in knotted or of[a] == of[b]:
                continue
            x, y = clusters[of[a]], clusters[of[b]]
            if {lines[i]["firm"] for i in x} & {lines[i]["firm"] for i in y}:
                continue
            cross = [(i, j) for i in x for j in y]
            if kind == "pair" and any(conflicts(lines[i], lines[j]) for i, j in cross):
                continue
            ends = frozenset((of[a], of[b]))
            shared = len(set(lines[a]["props"]) & set(lines[b]["props"]))
            if ends not in asked or shared > asked[ends][0]:
                asked[ends] = (shared, kind, a, b, cross)
    for _, kind, a, b, cross in asked.values():
        a, b = sorted((a, b), key=lambda i: list(FIRMS).index(lines[i]["firm"]))
        ask(kind, [a, b], ["same", "no"], {"same": [(a, b)]}, cross)
    for knot in knots:
        # A, B and C are linked but cannot all be one: offer every smaller set that holds no contradiction.
        top = min(len(knot), 3 if len(knot) > MAX_SUBSET_LINES else len(knot))
        sets = [s for n in range(2, top + 1) for s in itertools.combinations(sorted(knot), n) if consistent(lines, s)]
        joins = {f"p{n}": list(itertools.combinations(s, 2)) for n, s in enumerate(sets)}
        ask("group", sorted(knot), [*joins, "none"], joins)
    for x in lines:
        if x["candidates"]:
            ask("size", [x["line"]], [f"s{s}" for s in x["candidates"]] + ["out"])
    return {"lines": lines, "links": links, "clusters": clusters, "questions": questions, "telling": telling}


def closest(lines, pairs, telling, most=MOST_UNSAID, best=BEST) -> list:
    """Of all pairs that might be the same, ask only where each line is among the other's nearest in that firm."""
    def gap(a, b):
        x, y = lines[a], lines[b]
        return len(unsaid(x, y, telling)), abs(math.log(max(x["price_cents"], 1) / (x["size"] or 1)
                                                        / (max(y["price_cents"], 1) / (y["size"] or 1))))

    near = defaultdict(list)
    fit = [p for p in pairs if gap(*p)[0] <= most]
    for a, b in fit:
        near[a, lines[b]["firm"]].append((gap(a, b), b))
        near[b, lines[a]["firm"]].append((gap(a, b), a))
    kept = {key: {other for _, other in sorted(found)[:best]} for key, found in near.items()}
    return [(a, b) for a, b in fit if b in kept[a, lines[b]["firm"]] and a in kept[b, lines[a]["firm"]]]


def price_questions(lines, pairs) -> None:
    """A price per piece that is off by about a case says the case size of one line is wrong. It is asked."""
    per_piece = defaultdict(list)
    for x in lines:
        if x["size"]:
            per_piece[x["kind"]].append(x["price_cents"] / x["size"])
    usual = {kind: statistics.median_low(values) for kind, values in per_piece.items()}
    found = {}
    for a, b in sorted(pairs):
        x, y = lines[a], lines[b]
        if not (x["size"] and y["size"]):
            continue
        px, py = x["price_cents"] / x["size"], y["price_cents"] / y["size"]
        if max(px, py) < PRICE_RATIO * min(px, py):
            continue
        middle = usual[x["kind"]]
        odd, other = (x, y) if abs(math.log(px / middle)) > abs(math.log(py / middle)) else (y, x)
        implied = snap(odd["price_cents"] / (other["price_cents"] / other["size"]))
        if implied != odd["size"]:
            found.setdefault(odd["line"], (sorted({odd["size"], implied}), other["line"]))
    for i, (candidates, other) in found.items():
        lines[i].update(size=None, candidates=candidates, why_size="price", compared=other)


def scenarios(m: dict, members: list, questions: list, answers: dict):
    """Every allowed way to answer the questions of one group, given the answers already made.

    Yields (choice per question, lines by product, size per line).
    """
    lines = m["lines"]
    inside = set(members)
    fixed = [(a, b) for a, b in m["links"] if a in inside]
    choices = []
    for q in questions:
        said = answers.get(q["key"])
        choices.append([said] if said == OPEN or said in q["options"] else q["options"])
    if math.prod(map(len, choices)) > MAX_SCENARIOS:
        raise RuntimeError("A group of questions is too large to try every combination.")
    for combo in itertools.product(*choices):
        chosen, waived, refused = list(fixed), set(), []
        sizes = {i: lines[i]["size"] for i in members}
        for q, option in zip(questions, combo):
            if q["type"] == "size":
                sizes[q["lines"][0]] = int(option[1:]) if option.startswith("s") else None
                continue
            picked = q["joins"].get(option, [])
            chosen += picked
            if q["type"] == "barcode" and option == "same":  # a person says the difference is a typing fault
                waived |= {frozenset(p) for p in q["cross"]}
            if option == "no":
                refused += q["joins"]["same"]
            if option == "none":
                refused += [p for pairs in q["joins"].values() for p in pairs]
        parts = components(members, chosen)
        where = {i: n for n, part in enumerate(parts) for i in part}
        bad = any(where[a] == where[b] for a, b in refused) or any(
            lines[a]["firm"] == lines[b]["firm"] or (conflicts(lines[a], lines[b]) and frozenset((a, b)) not in waived)
            for part in parts for a, b in itertools.combinations(part, 2))
        if not bad:
            yield combo, parts, sizes


def nothing_joined(question) -> str:
    return {"size": "out", "group": "none"}.get(question["type"], "no")


def groups_of(m: dict):
    """Sets of lines whose questions can touch each other. Questions of two groups never do."""
    lines = m["lines"]
    ties = list(m["links"])
    for q in m["questions"].values():
        ties += [(q["lines"][0], other) for other in q["lines"][1:]]
    asked = defaultdict(list)
    parts = components(range(len(lines)), ties)
    where = {i: n for n, part in enumerate(parts) for i in part}
    for q in m["questions"].values():
        asked[where[q["lines"][0]]].append(q)
    return parts, asked


def database(lists, relabel=(), answers=None, m=None, links=None, sizes=None) -> sqlite3.Connection:
    """The three layers: lists as they came, lines in pieces, joined products with their old numbers."""
    m = m or model(lists, relabel)
    if links is None:
        links, sizes = state(m, answers or {})[:2]
    db = sqlite3.connect(":memory:")
    columns = ("part_number", "description", "unit", "pack_size", "barcode", "price", "on_shelf", "used_13_weeks",
               "sold_last_month")
    db.execute(f"CREATE TABLE raw (firm TEXT, {', '.join(c + ' TEXT' for c in columns)})")
    db.executemany(f"INSERT INTO raw VALUES ({','.join('?' * 10)})",
                   [(x["firm"], *(x["row"][c] for c in columns)) for x in m["lines"]])
    db.execute("CREATE TABLE lines (line INTEGER PRIMARY KEY, firm TEXT, part_number TEXT, kind TEXT, size INTEGER,"
               " price_cents INTEGER, on_shelf INTEGER, used INTEGER, sold INTEGER)")
    db.executemany("INSERT INTO lines VALUES (?,?,?,?,?,?,?,?,?)",
                   [(x["line"], x["firm"], x["part_number"], x["kind"], sizes.get(x["line"], x["size"]),
                     x["price_cents"], x["on_shelf"], x["used"], x["sold"]) for x in m["lines"]])
    db.execute(sql("pieces"))
    db.execute("CREATE TABLE link (a INTEGER, b INTEGER)")
    db.execute("CREATE INDEX link_a ON link (a)")
    db.executemany("INSERT INTO link VALUES (?,?)", [p for a, b in links for p in ((a, b), (b, a))])
    db.execute("CREATE TABLE old_numbers (firm TEXT, part_number TEXT, line INTEGER, product INTEGER,"
               " PRIMARY KEY (firm, part_number))")
    db.execute(sql("join"))
    db.execute("CREATE TABLE members (scenario INTEGER, product INTEGER, line INTEGER, size INTEGER)")
    return db


def totals(db: sqlite3.Connection) -> dict:
    rows = db.execute(sql("totals")).fetchall()
    return {
        "ok": all(r[1] == r[2] and r[3] == r[4] and r[5] == r[6] for r in rows),
        "numbers": sum(r[2] for r in rows),
        "pieces_before": int(sum(r[3] for r in rows)), "pieces_after": int(sum(r[4] for r in rows)),
        "cents_before": sum(r[5] for r in rows), "cents_after": sum(r[6] for r in rows),
    }


def held(questions, answers) -> dict:
    return {q["key"]: answers[q["key"]] if answers.get(q["key"], "cannot") != "cannot" else OPEN for q in questions}


def state(m: dict, answers: dict):
    """The links and case sizes that hold now: what the rules are sure of and what the visitor has said."""
    parts, asked = groups_of(m)
    links, sizes = list(m["links"]), {}
    for n, questions in asked.items():
        now = held(questions, answers)
        found = next(scenarios(m, parts[n], questions, now), None)
        if found is None:
            raise ValueError("These answers contradict each other.")
        combo, _, group_sizes = found
        for q, option in zip(questions, combo):
            links += q["joins"].get(option, [])
        sizes |= group_sizes
    return links, sizes, parts, asked


def check_answers(m: dict, answers: dict) -> None:
    for key, option in answers.items():
        q = m["questions"].get(key)
        if q is None:
            raise ValueError("That question does not exist.")
        if option != "cannot" and option not in q["options"]:
            raise ValueError("That is not one of the answers to this question.")


def run(lists: dict, answers: dict | None = None, relabel=()) -> dict:
    answers = answers or {}
    m = model(lists, relabel)
    check_answers(m, answers)
    links, sizes, parts, asked = state(m, answers)
    db = database(lists, relabel, m=m, links=links, sizes=sizes)
    lines = m["lines"]

    # Scenario 0 is what holds now. Every other one is a way of answering one group's open questions.
    db.execute("INSERT INTO members SELECT 0, o.product, o.line, l.size FROM old_numbers o JOIN lines l USING (line)")
    rows, number = [], 0
    ranges = {}   # group: [(scenario, choice)]
    for n, questions in asked.items():
        ranges[n] = []
        for combo, split, group_sizes in scenarios(m, parts[n], questions, {}):
            number += 1
            ranges[n].append((number, combo))
            rows += [(number, part[0], i, group_sizes[i]) for part in split for i in part]
    db.executemany("INSERT INTO members VALUES (?,?,?,?)", rows)
    saved, per_line = defaultdict(int), {}
    for row in db.execute(sql("purchase")):
        scenario, product, line = row[:3]
        saved[scenario] += row[10]
        if scenario == 0:
            per_line[line] = dict(zip(("shelf", "need", "missing", "spare", "price_cents", "size", "covered",
                                       "saved", "bought"), row[3:]))

    can_wait = sum(v["saved"] for v in per_line.values())
    up_to, listed = can_wait, []
    product_of = dict(db.execute("SELECT line, product FROM old_numbers"))
    for n, questions in asked.items():
        inside = set(parts[n])
        here = sum(per_line[i]["saved"] for i in inside if i in per_line)
        keys = [q["key"] for q in questions]

        def fits(combo, skip=None, keys=keys):
            return all(answers.get(k, "cannot") in ("cannot", c) for k, c in zip(keys, combo, strict=True) if k != skip)

        up_to += max(saved[s] for s, combo in ranges[n] if fits(combo)) - here
        for at, q in enumerate(questions):
            none = nothing_joined(q)
            open_to = [(saved[s], combo) for s, combo in ranges[n] if fits(combo, q["key"])]
            yes = max((v for v, combo in open_to if combo[at] != none), default=0)
            no = max((v for v, combo in open_to if combo[at] == none), default=0)
            card = describe(m, q, answers, parts[n], questions, max(yes - no, 0))
            if q["key"] in answers and answers[q["key"]] != "cannot" or not settled(q, card, product_of):
                listed.append(card)
    order = {x["line"]: x["line"] for x in lines}
    listed.sort(key=lambda q: (q["answer"] == "cannot", -q["money"], min(order[i] for i in q["at"]), q["key"]))

    of_product = defaultdict(list)
    for line, product in db.execute("SELECT line, product FROM old_numbers ORDER BY line"):
        of_product[product].append(line)
    products = [product_card(m, members, per_line, answers) for members in of_product.values() if len(members) > 1]
    products.sort(key=lambda p: (-p["saved"], p["name"], p["members"][0]["part_number"]))
    return {
        "can_wait": can_wait, "up_to": up_to,
        "purchase": sum(v["bought"] for v in per_line.values()),
        "lines": len(lines),
        "left_out": sum(sizes.get(x["line"], x["size"]) is None for x in lines),
        "questions": listed,
        "products": products,
        "example": example(products),
        "check": totals(db),
    }


def settled(q, card, product_of) -> bool:
    if q["type"] == "size":
        return False
    if q["type"] != "group" and product_of[q["lines"][0]] == product_of[q["lines"][1]]:
        return True
    return not any(o["allowed"] for o in card["options"] if o["id"] not in ("no", "none", "cannot"))


def product_name(m, members) -> str:
    props, kind = {}, None
    for i in members:
        props = {**m["lines"][i]["props"], **props}
        kind = kind or m["lines"][i]["kind"]
    parts = [KIND_NAMES.get(kind, "product with an unread name")]
    parts += [in_words(p, props[p]) for p in PROPERTIES if p in props]
    return ", ".join(parts)


def line_card(x) -> dict:
    return {"firm": FIRMS[x["firm"]], "part_number": x["part_number"], "description": x["row"]["description"],
            "unit": x["row"]["unit"], "pack_size": x["row"]["pack_size"], "barcode": x["row"]["barcode"],
            "price_cents": x["price_cents"], "on_shelf": x["on_shelf"], "used": x["used"], "sold": x["sold"]}


def reasons(m, members, answers) -> list[str]:
    lines, out = m["lines"], []
    inside = set(members)
    links = [p for p in m["links"] if p[0] in inside]
    codes = [(a, b) for a, b in links if lines[a]["code"] and lines[a]["code"] == lines[b]["code"]]
    for a, b in codes:
        x, y = lines[a], lines[b]
        relabeled = x if x["was"] else y if y["was"] else None
        if relabeled:
            out.append(f"{FIRMS[relabeled['firm']]} put its own label on this one. Its relabel record names the old "
                       f"barcode, {relabeled['was']}, and the other list carries it.")
        else:
            out.append(f"{FIRMS[x['firm']]} and {FIRMS[y['firm']]} list the same barcode, {x['code']}.")
    alike = defaultdict(set)
    for a, b in links:
        if (a, b) not in codes:
            shared = ", ".join(in_words(p, lines[a]["props"][p]) for p in PROPERTIES if p in lines[a]["props"])
            alike[shared] |= {lines[a]["firm"], lines[b]["firm"]}
    for shared, firms in alike.items():
        names = [name for firm, name in FIRMS.items() if firm in firms]
        none = "Neither says something the other leaves" if len(names) == 2 else "None says something the others leave"
        out.append(f"{', '.join(names[:-1])} and {names[-1]} write the same things: {shared}. {none} out.")
    if any(q["type"] != "size" and set(q["joins"].get(answers.get(q["key"]), [(-1, -1)])[0]) <= inside
           for q in m["questions"].values() if q["key"] in answers):
        out.append("You said these are the same product.")
    return list(dict.fromkeys(out))


def product_card(m, members, per_line, answers) -> dict:
    cards = []
    for i in members:
        x, sum_ = m["lines"][i], per_line.get(i)
        card = line_card(x)
        card.update({k: sum_[k] if sum_ else None for k in
                     ("shelf", "need", "missing", "spare", "size", "covered", "saved", "bought")})
        card["sold_pieces"] = x["sold"] * sum_["size"] if sum_ else None
        card["used_pieces"] = x["used"] * sum_["size"] if sum_ else None
        cards.append(card)
    return {"id": " + ".join(f"{c['firm']} {c['part_number']}" for c in cards), "name": product_name(m, members),
            "members": cards, "reasons": reasons(m, members, answers),
            "saved": sum(c["saved"] or 0 for c in cards), "pieces": sum(c["covered"] or 0 for c in cards)}


def example(products):
    """The biggest sum that fits one line: one firm short, one firm with pieces to spare."""
    for p in products:
        short = [c for c in p["members"] if c["covered"]]
        spare = [c for c in p["members"] if c["spare"]]
        if len(short) == 1 and len(spare) == 1:
            s, h = short[0], spare[0]
            return {"name": p["name"], "short_firm": s["firm"], "short_number": s["part_number"],
                    "missing": s["missing"], "spare_firm": h["firm"], "spare_number": h["part_number"],
                    "spare": h["spare"], "pieces": s["covered"], "price_cents": s["price_cents"],
                    "size": s["size"], "saved": s["saved"]}
    return None


def compare(x, y) -> dict:
    both, differs, only = [], [], []
    if x["kind"] and x["kind"] == y["kind"]:
        both.append(KIND_NAMES[x["kind"]])
    elif x["kind"] and y["kind"]:
        differs.append(f"kind of product: {KIND_NAMES[x['kind']]} against {KIND_NAMES[y['kind']]}")
    neither = []
    for p in PROPERTIES:
        a, b = x["props"].get(p), y["props"].get(p)
        if a is not None and b is not None:
            if differ(p, a, b):
                differs.append(f"{PROPERTY_NAMES[p]}: {in_words(p, a)} against {in_words(p, b)}")
            else:
                both.append(in_words(p, a))
        elif a is not None:
            only.append(f"Only the first says: {in_words(p, a)}.")
        elif b is not None:
            only.append(f"Only the second says: {in_words(p, b)}.")
        else:
            neither.append(p)
    for n, mine, theirs in (("first", x, y), ("second", y, x)):
        words = mine["extra"] - theirs["extra"]
        if words:
            only.append(f"Only the {n} writes: {in_words('extra', words)}.")
    return {"both": both, "differs": differs, "unsaid": only, "neither": neither}


def size_evidence(m, x) -> str:
    row = x["row"]
    if x["why_size"] == "price":
        other = m["lines"][x["compared"]]
        return (f"As listed, one piece would cost far more or far less than the ${other['price_cents'] / 100:,.2f} "
                f"per {other['row']['unit']} that {FIRMS[other['firm']]} lists for what looks like the same thing.")
    written = read(row["description"]).get("pack")
    said = [f"the unit column says {row['unit']}"]
    if row["pack_size"]:
        said.append(f"the pack size column says {row['pack_size']}")
    if written:
        said.append(f"the description says {written}")
    return "The list disagrees with itself: " + ", ".join(said) + "."


def describe(m, q, answers, members, group_questions, money) -> dict:
    lines = [m["lines"][i] for i in q["lines"]]
    out = {"key": q["key"], "type": q["type"], "money": money, "answer": answers.get(q["key"]),
           "lines": [line_card(x) for x in lines], "at": q["lines"], "both": [], "differs": [], "unsaid": [],
           "proof": ""}
    if q["type"] == "size":
        x = lines[0]
        sizes = " or ".join(map(str, x["candidates"]))
        unit = x["row"]["unit"].split("/")[0]
        out["title"] = f"Is one {unit} of this line {sizes} pieces?"
        out["proof"] = size_evidence(m, x)
        labels = {f"s{s}": f"{s} piece{'s' if s > 1 else ''}" for s in x["candidates"]}
    elif q["type"] == "group":
        out["title"] = "These lines are linked, but they cannot all be one product. Which are the same?"
        names = {i: f"{FIRMS[m['lines'][i]['firm']]} {m['lines'][i]['part_number']}" for i in q["lines"]}
        labels = {o: "Same: " + " and ".join(names[i] for i in sorted({i for p in pairs for i in p}))
                  for o, pairs in q["joins"].items()}
        labels["none"] = "None of them"
        clash = [compare(x, y)["differs"] for x, y in itertools.combinations(lines, 2)]
        out["differs"] = sorted({d for found in clash for d in found})
        twice = [name for firm, name in FIRMS.items() if sum(x["firm"] == firm for x in lines) > 1]
        why = ("A group may not hold a difference" if out["differs"]
               else f"{' and '.join(twice)} has two numbers here, and a firm lists a product only once")
        out["proof"] = why + ", so nothing here is joined until you say."
    else:
        out.update(compare(*lines))
        out.pop("neither")
        out["title"] = "Is this the same product?"
        codes = [x["code"] for x in lines]
        if codes[0] and codes[0] == codes[1]:
            out["proof"] = "Same barcode, yet the words differ. One of the two is probably typed wrong."
        elif all(codes):
            out["proof"] = "The two barcodes differ. That proves nothing: a case and a single pack have their own."
        else:
            out["proof"] = "No barcode on at least one of the two."
        labels = {"same": "Same product", "no": "Not the same"}
    out["options"] = []
    for option in [o for o in q["options"] if o != "out"]:
        trial = {k: v for k, v in answers.items() if k != q["key"]}
        now = held(group_questions, trial) | {q["key"]: option}
        allowed = next(scenarios(m, members, group_questions, now), None) is not None
        out["options"].append({"id": option, "label": labels[option], "allowed": allowed,
                               "why": "" if allowed else
                               "Not possible with your other answers: one product would hold a difference or two numbers of one firm."})
    out["options"].append({"id": "cannot", "label": "I cannot tell", "allowed": True, "why": ""})
    return out
