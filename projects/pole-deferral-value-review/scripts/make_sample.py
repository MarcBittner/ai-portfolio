"""Write the invented sample files into data/. Same seed, same files.

The coordinates are in open ocean on purpose, so that no real place is meant.
"""
import csv
import random
import sys
from datetime import date, timedelta
from math import cos, pi, radians, sin
from pathlib import Path

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "src"))

from polereview import intake, ranges, rules, strength
from polereview.workspace import Workspace

SEED = 2026
DATA = ROOT / "data"
REVIEW = date(2026, 12, 18)
CLOSED = date(2026, 11, 30)
DISTRICTS = {"River": 4, "North": 4, "Hill": 3, "Coast": 3}
QUARTERS = [("2026-Q1", date(2026, 3, 31), date(2026, 4, 14), date(2026, 2, 28), 200),
            ("2026-Q2", date(2026, 6, 30), date(2026, 7, 13), date(2026, 5, 31), 360),
            ("2026-Q3", date(2026, 9, 30), date(2026, 10, 12), date(2026, 8, 31), 530)]
AGREED = {"target_poles": 680, "target_date": date(2026, 12, 31), "results_days": 14,
          "closed_through": CLOSED, "review_date": REVIEW}
M_PER_FT = 0.3048
rng = random.Random(SEED)


def day(start: date, a: int, b: int) -> date:
    return start + timedelta(days=rng.randint(a, b))


def pick(options: dict):
    return rng.choices(list(options), list(options.values()))[0]


def make_poles() -> list[dict]:
    poles, number = [], 1
    circuits = [(d, i) for d, n in DISTRICTS.items() for i in range(n)]
    sizes = [214] * 14
    sizes[-1] += 3000 - sum(sizes)
    for c, ((district, _), size) in enumerate(zip(circuits, sizes, strict=True)):
        lat, lon, heading = 30 + c * 0.035, -140.0, 0.0
        elevation = {"River": 180, "North": 900, "Hill": 3350, "Coast": 40}[district]
        diameter = rng.choice([0.398, 0.563, 0.72, 0.858])
        tension = {0.398: 1200, 0.563: 1700, 0.72: 2100, 0.858: 2600}[diameter]
        weight = {0.398: 0.145, 0.563: 0.29, 0.72: 0.43, 0.858: 0.66}[diameter]
        spans = [round(rng.triangular(140, 340, 220)) for _ in range(size + 1)]
        built = rng.randint(1955, 1988)
        for i in range(size):
            turn = rng.choice([0, 0, 0, 0, 0, 0, 0, rng.uniform(1, 7)]) * (-1 if heading > 0 else 1)
            heading = max(-25, min(25, heading + turn))
            elevation = max(5, elevation + rng.uniform(-14, 14))
            length = pick({35: 2, 40: 5, 45: 4, 50: 1})
            row = {
                "pole_id": f"{number:04d}", "circuit": f"C-{c + 1:02d}", "district": district,
                "latitude": lat, "longitude": lon, "length_ft": length,
                "species": pick({"douglas fir": 6, "southern pine": 2, "western red cedar": 3}),
                "year_set": min(2022, built + pick({rng.randint(0, 6): 6, rng.randint(15, 34): 3})),
                "construction_grade": pick({"A": 2, "B": 7, "C": 1.5}), "elevation_ft": round(elevation),
                "span_back_ft": spans[i], "span_ahead_ft": spans[i + 1], "line_angle_deg": round(abs(turn), 1),
                "conductor_count": pick({3: 8, 4: 2, 1: 1}), "conductor_diameter_in": diameter,
                "conductor_height_ft": length - (0.1 * length + 2) - rng.choice([0, 0.5, 1]),
                "conductor_weight_lb_ft": weight, "conductor_offset_ft": rng.choice([0, 0, 0.5, 1]),
                "conductor_tension_lb": tension, "cable_count": pick({0: 3, 1: 4, 2: 3}), "equipment": "",
                "model_safety_factor": None}
            if row["cable_count"]:
                row |= {"cable_diameter_in": rng.choice([1.1, 1.6, 2.2]), "cable_height_ft": rng.choice([20, 21, 22]),
                        "cable_tension_lb": rng.choice([500, 800])}
            if rng.random() < 0.18:
                row |= {"equipment": "transformer", "equipment_weight_lb": rng.choice([450, 700, 1000]),
                        "equipment_offset_ft": 1.5, "equipment_height_ft": length - 14, "equipment_area_sqft": 6,
                        "equipment_face": "round"}
            elif rng.random() < 0.05:
                row |= {"equipment": "cabinet", "equipment_weight_lb": 160, "equipment_offset_ft": 1,
                        "equipment_height_ft": 11, "equipment_area_sqft": 5, "equipment_face": "flat"}
            poles.append(row)
            number += 1
            step = spans[i + 1] * M_PER_FT / 111_320
            lat += step * sin(radians(heading))
            lon += step * cos(radians(heading)) / cos(radians(lat))
    return poles


def as_pole(row: dict) -> strength.Pole:
    return strength.Pole(grade=row["construction_grade"], **{
        f: row[f] for f in strength.Pole.__slots__ if f != "grade" and row.get(f) is not None})


def true_inputs(row: dict, circ: float, shell: float) -> strength.Inputs:
    return strength.Inputs(circ, shell, (row["span_back_ft"] + row["span_ahead_ft"]) / 2, row["line_angle_deg"],
                           row["conductor_tension_lb"], row.get("cable_diameter_in") or 0)


def set_class_and_condition(row: dict) -> None:
    """The lightest class that met the rule when new, then years of loss.

    Most cables of other companies came later, and nobody sized the pole for them. That is what makes poles fail here.
    """
    margin = rng.uniform(1.0, 1.15)
    first = row | ({"cable_count": 0} if rng.random() < 0.7 else {})
    for number in "54321":
        row["pole_class"] = first["pole_class"] = number
        new = rules.new_circumference(row["species"], row["length_ft"], number)
        if strength.factor(as_pole(first), true_inputs(row, new, new)) >= margin * rules.NEW_FACTOR[
                row["construction_grade"]]:
            break
    age = REVIEW.year - row["year_set"]
    loss = min(0.3, age / 100 * pick({rng.uniform(0, 0.1): 5, rng.uniform(0.1, 0.3): 3, rng.uniform(0.3, 0.55): 2.5}))
    row["true_circ"] = round(new * rng.uniform(1.0, 1.05) * (1 - loss), 1)
    radius = row["true_circ"] / 2 / pi
    row["true_shell"] = round(radius if rng.random() < 0.7 else radius * rng.uniform(0.35, 0.9), 1)


def set_sources(row: dict, planned: bool) -> None:
    def put(name: str, column: str, value, source: str, start: date) -> None:
        row[column] = value
        row[f"{name}_source"] = source
        row[f"{name}_date"] = "" if source == "assumed" else start.isoformat()

    checked = day(date(2025, 12, 20), 0, 330) if planned else day(date(2022, 1, 5), 0, 1200)
    row["checked_on"] = checked
    old = date(row["year_set"], 7, 1)
    kind = pick({"both": 68, "shell only": 16, "circ only": 5, "neither": 11}) if planned else pick(
        {"both": 25, "shell only": 10, "circ only": 25, "neither": 40})
    circ_ok, shell_ok = kind in ("both", "circ only"), kind in ("both", "shell only")
    if circ_ok:
        put("groundline_circumference", "groundline_circumference_in", row["true_circ"], "measured", checked)
    elif rng.random() < 0.5:
        put("groundline_circumference", "groundline_circumference_in",
            rules.new_circumference(row["species"], row["length_ft"], row["pole_class"]), "from drawing", old)
    else:
        put("groundline_circumference", "groundline_circumference_in", "", "assumed", old)
    put("remaining_shell", "remaining_shell_in", row["true_shell"] if shell_ok else "",
        "measured" if shell_ok else "assumed", checked)
    put("span", "span_source", "", "", old)
    span = "measured" if kind == "both" else pick({"measured": 6, "from drawing": 3, "assumed": 1})
    row["span_source"], row["span_date"] = span, "" if span == "assumed" else (
        checked if span == "measured" else old).isoformat()
    put("line_angle", "line_angle_deg", row["line_angle_deg"],
        pick({"measured": 5, "from drawing": 4, "assumed": 1}), old)
    put("conductor_tension", "conductor_tension_lb", row["conductor_tension_lb"],
        pick({"from drawing": 9, "assumed": 1}), old)
    if row["cable_count"]:
        put("cable_diameter", "cable_diameter_in", row["cable_diameter_in"],
            pick({"measured": 6, "from drawing": 2, "assumed": 1}), checked)


def tour_poles(by_id: dict[str, dict]) -> None:
    """The poles that the tour opens. Their loads are chosen, their results are not."""
    exact = {"span_source": "measured", "line_angle_source": "measured", "conductor_tension_source": "measured",
             "cable_diameter_source": "measured", "remaining_shell_source": "measured"}
    dates = {k.replace("_source", "_date"): "2026-09-02" for k in exact}
    for swapped in (by_id["0733"], by_id["0734"]):
        circ = rules.new_circumference(swapped["species"], swapped["length_ft"], swapped["pole_class"])
        swapped |= exact | dates | {
            "cable_count": 0, "equipment": "", "groundline_circumference_in": circ,
            "groundline_circumference_source": "measured", "groundline_circumference_date": "2026-09-02",
            "remaining_shell_in": round(circ / 2 / pi, 1)}
    a = by_id["0412"]
    a |= exact | dates | {
        "length_ft": 45, "species": "douglas fir", "pole_class": "3", "construction_grade": "B", "year_set": 1968,
        "elevation_ft": 210, "line_angle_deg": 3.0, "conductor_count": 3, "conductor_height_ft": 38,
        "conductor_offset_ft": 0.5, "cable_count": 2, "cable_diameter_in": 1.1, "cable_height_ft": 22,
        "cable_tension_lb": 500, "equipment": "transformer", "equipment_weight_lb": 700, "equipment_offset_ft": 1.5,
        "equipment_height_ft": 31, "equipment_area_sqft": 6, "equipment_face": "round",
        "groundline_circumference_in": 36.9, "groundline_circumference_source": "measured",
        "groundline_circumference_date": "2026-09-02", "remaining_shell_in": 4.6}
    b = by_id["1187"]
    b |= exact | dates | {
        "length_ft": 40, "species": "southern pine", "pole_class": "4", "construction_grade": "B", "year_set": 1961,
        "line_angle_deg": 1.5, "conductor_count": 3, "conductor_height_ft": 33.5, "conductor_offset_ft": 0,
        "cable_count": 2, "cable_height_ft": 21, "cable_tension_lb": 500, "equipment": "",
        "groundline_circumference_in": "", "groundline_circumference_source": "assumed",
        "groundline_circumference_date": "", "remaining_shell_in": 5.0, "cable_diameter_in": 1.0}
    for n in range(50, 300):
        b["cable_diameter_in"] = n / 100
        span = ranges.of(numbers(b), ranges.DEFAULTS, REVIEW.year)
        keep_at, replace_at = strength.break_even(as_pole(b), span, "circ")
        if keep_at and replace_at and 30.13 < keep_at < 30.19:
            break
    else:
        raise SystemExit("no cable size gives pole 1187 the break-even the tour shows")


def numbers(row: dict) -> dict:
    out = dict(row)
    for f in ("groundline_circumference_in", "remaining_shell_in", "cable_diameter_in"):
        out[f] = float(row[f]) if row.get(f) not in ("", None) else None
    out["cable_diameter_in"] = out["cable_diameter_in"] or 0
    for f in ranges.FIELDS.values():
        out[f + "_source"] = intake.SOURCES[row.get(f + "_source") or ""]
    return out


def verdict(row: dict) -> tuple[str, bool]:
    at_least = strength.limit(row["construction_grade"])
    if row["model_safety_factor"]:
        return strength.decide(row["model_safety_factor"], row["model_safety_factor"], at_least), True
    r = numbers(row)
    low, high = strength.corners(as_pole(row), ranges.of(r, ranges.DEFAULTS, REVIEW.year))
    return strength.decide(low, high, at_least), all(ranges.source(r, n) == "measured" for n in ("circ", "shell"))


def make_order(row: dict, plan: dict, number: int) -> dict:
    decision, measured = verdict(row)
    result = date.fromisoformat(row["result_date"])
    due = date(plan["planned_year"], rng.randint(1, 12), rng.randint(1, 28))
    order = {"order_id": f"WO-{number}", "circuit": row["circuit"], "district": row["district"],
             "planner": f"{row['district']} desk {rng.choice([1, 1, 2, 2, 3])}", "order_type": "replace",
             "state": "open", "changed_date": "", "due_date": due.isoformat(), "new_date": ""}

    def change(state: str, a: int = 4, b: int = 75, start: date = result) -> None:
        when = day(start, a, b)
        if when <= REVIEW - timedelta(days=3):
            order.update(state=state, changed_date=when.isoformat())
            if state == "moved":
                order["new_date"] = due.replace(year=due.year + rng.choice([5, 8, 10, 12])).isoformat()

    if row["pole_id"] == "0412":
        return order
    if row["pole_id"] in ("0733", "0734"):
        change("cancelled", 10, 30)
        return order
    if decision == "keep" and measured:
        still_open = {"River": 0.76, "North": 0.09, "Hill": 0.08, "Coast": 0.06}[row["district"]]
        kind = "open" if rng.random() < still_open else pick({"cancelled": 60, "moved": 30, "done": 6, "early": 4})
        if kind == "early":
            change("cancelled", 5, 40, result - timedelta(days=60))
        elif kind != "open":
            change(kind)
    elif decision == "replace":
        kind = pick({"open": 45, "done": 45, "reinforce": 10})
        if kind == "reinforce":
            order["order_type"] = "reinforce"
        if kind != "open":
            change("done", 10, 120)
    elif rng.random() < 0.08:
        change("done", 10, 120)
    return order


def write(name: str, rows: list[dict], columns: list[str]) -> None:
    with (DATA / name).open("w", newline="") as f:
        out = csv.DictWriter(f, columns, extrasaction="ignore", lineterminator="\n")
        out.writeheader()
        out.writerows(rows)


def make_orders(planned: list[dict], plans: dict, others: list[dict], poles: list[dict]) -> tuple[list, list]:
    orders, truth = [], []

    def add(row: dict, plan: dict, ref: str, at: tuple | None, expected: str) -> dict:
        order = make_order(row, plan, 70001 + len(orders) * 3)
        order["pole_ref"] = ref
        order["latitude"], order["longitude"] = (f"{at[0]:.6f}", f"{at[1]:.6f}") if at else ("", "")
        orders.append(order)
        truth.append({"order_id": order["order_id"], "pole_id": row["pole_id"], "expected": expected})
        return order

    def near(row: dict, metres: float) -> tuple:
        a = rng.uniform(0, 2 * pi)
        return (row["latitude"] + metres * sin(a) / 111_320,
                row["longitude"] + metres * cos(a) / 111_320 / cos(radians(row["latitude"])))

    special = {"0412", "1187", "0733", "0734", "1520", "1521"}
    by_id = {p["pole_id"]: p for p in poles}
    for a, b in (("0733", "0734"), ("0734", "0733")):
        add(by_id[a], plans[a], f"P-0{b}", near(by_id[a], 2), "ambiguous")
    for p in ("1520", "1521"):
        x, y = by_id["1520"], by_id["1521"]
        share = 0.4 if p == "1520" else 0.6
        at = (x["latitude"] + share * (y["latitude"] - x["latitude"]),
              x["longitude"] + share * (y["longitude"] - x["longitude"]))
        add(by_id[p], plans[p], "", at, "ambiguous")
    add(by_id["0412"], plans["0412"], "P-00412", near(by_id["0412"], 3), "id")
    add(by_id["1187"], plans["1187"], " 1187", near(by_id["1187"], 3), "id")

    rest = [p for p in planned if p["pole_id"] not in special]
    rng.shuffle(rest)
    without, rest = rest[:22], rest[22:]
    for row in without:
        row["no_order"] = True
    for i, row in enumerate(rest):
        n = int(row["pole_id"])
        if i < 118:
            add(row, plans[row["pole_id"]], "", near(row, rng.uniform(0.5, 6)), "position")
        elif i < 148:
            add(row, plans[row["pole_id"]], f"{n}A", near(row, rng.uniform(1, 9)), "id")
        elif i < 153:
            add(row, plans[row["pole_id"]], f"{n}B", None, "ambiguous")
        elif i < 160:
            add(row, plans[row["pole_id"]], "", None, "none")
        elif i < 165:
            add(row, plans[row["pole_id"]], f"P-9{n:04d}", (row["latitude"] + 0.0004, row["longitude"]), "none")
        else:
            ref = rng.choice([f"P-{n:05d}", f"{n:04d}", f" {n}", f"p {n}", f"Pole {n:04d}", f"{n:04d} "])
            add(row, plans[row["pole_id"]], ref, near(row, rng.uniform(1, 9)) if rng.random() < 0.8 else None, "id")
    for row in others:
        plan = {"planned_year": rng.choice([2026, 2027])}
        add(row, plan, f"P-{int(row['pole_id']):05d}", near(row, 3), "id")
    order = list(range(len(orders)))
    rng.shuffle(order)
    return [orders[i] for i in order], truth


def main() -> None:
    DATA.mkdir(exist_ok=True)
    poles = make_poles()
    by_id = {p["pole_id"]: p for p in poles}
    # Two poles that really stand six metres apart, as at a street corner.
    by_id["1521"]["latitude"] = by_id["1520"]["latitude"] + 6 / 111_320
    by_id["1521"]["longitude"] = by_id["1520"]["longitude"]
    special = {"0412", "1187", "0733", "0734", "1520", "1521"}
    for p in poles:
        set_class_and_condition(p)
    oldest = sorted((p for p in poles if p["pole_id"] not in special), key=lambda p: p["year_set"] + rng.uniform(0, 45))
    planned = [by_id[i] for i in sorted(special)] + oldest[:1094]
    chosen = {p["pole_id"] for p in planned}
    for p in poles:
        set_sources(p, p["pole_id"] in chosen)
    tour_poles(by_id)

    plan_rows, plans = [], {}
    for p in planned:
        sent = p.pop("checked_on") if p["pole_id"] not in ("0412", "1187", "0733", "0734") else date(2026, 9, 2)
        p["result_date"] = day(sent, 4, 12 if rng.random() < 0.93 else 24).isoformat()
        cost = 9_000 + 420 * (p["length_ft"] - 30) + (5_200 if p["equipment"] else 0) + rng.randint(0, 9) * 1_000
        cost = {"0412": 23_400, "1187": 38_600}.get(p["pole_id"], cost)
        plans[p["pole_id"]] = {
            "pole_id": p["pole_id"], "planned_year": rng.choice([2026, 2027, 2027, 2028]), "cost": cost,
            "reason": "age over 45 years" if REVIEW.year - p["year_set"] > 45 and rng.random() < 0.8 else
            rng.choice(["visual: weathered top", "visual: shell rot suspected", "visual: checks and splits"]),
            "sent_for_check": sent.isoformat()}
        if rng.random() < 0.1 and p["pole_id"] not in special:
            _, high = strength.corners(as_pole(p), ranges.of(numbers(p), ranges.DEFAULTS, REVIEW.year))
            p["model_safety_factor"] = round(high * rng.uniform(0.85, 1.0), 2)
        plan_rows.append(plans[p["pole_id"]])
    for i in range(5):
        plan_rows.append(plan_rows[20 + i] | {"pole_id": f"{4012 + 7 * i}", "cost": 14_000 + 500 * i})
    plan_rows.sort(key=lambda r: r["pole_id"])

    others = rng.sample([p for p in poles if p["pole_id"] not in chosen], 45)
    for p in others:
        p["result_date"] = "2026-06-01"
    orders, truth = make_orders(planned, plans, others, poles)
    for p in others:
        p["result_date"] = ""
    for p in poles:
        p["latitude"], p["longitude"] = f"{p['latitude']:.6f}", f"{p['longitude']:.6f}"

    write("poles.csv", poles, [c.name for c in intake.POLES])
    write("plan.csv", plan_rows, [c.name for c in intake.PLAN])
    order_columns = [c.name for c in intake.ORDERS]
    write("work_orders.csv", orders, order_columns)
    write("truth.csv", truth, ["order_id", "pole_id", "expected"])
    (DATA / "agreed.yaml").write_text(
        "# What the contract of the invented utility promised, and how far its finance team has closed the books.\n"
        + "".join(f"{k}: {v}\n" for k, v in AGREED.items()))
    for old in ("signed_poles.csv", "signed_quarters.csv"):
        (DATA / old).unlink(missing_ok=True)
    write_signed(Workspace.sample(DATA))
    write_late(Workspace.sample(DATA), orders, order_columns)


def write_signed(w: Workspace) -> None:
    """Each past quarter, as it stood on its last day: running totals since the start of the contract."""
    a, rows, quarters = w.assumptions, [], []
    average = w.db.execute("SELECT avg(cost) FROM ledger").fetchone()[0]

    def worth(cost: float, years: float) -> float:
        return cost * (1 - ((1 + a["cost_growth"]) / (1 + a["discount_rate"])) ** years)

    for name, end, signed_on, closed, target in QUARTERS:
        total = {k: [0, 0.0] for k in ("proven", "used", "booked")}
        for r in w.ledger_rows("proven"):
            if r["result_date"] > end:
                continue
            used = r["used"] and r["changed_date"] <= end
            booked = used and r["changed_date"] <= closed
            moved = r["years_moved"] if used else None
            rows.append({"quarter": name, "pole_id": r["pole_id"], "cost": r["cost"],
                         "years_moved": "" if moved is None else repr(moved), "used": int(used), "booked": int(booked)})
            years = a["deferral_years"]
            for key, on, n in (("proven", True, years), ("used", used, min(years, moved if moved is not None else years)),
                               ("booked", booked, min(years, moved if moved is not None else years))):
                if on:
                    total[key][0] += 1
                    total[key][1] += worth(r["cost"], n)
        quarters.append({
            "quarter": name, "signed_on": signed_on, "closed_through": closed, "discount_rate": a["discount_rate"],
            "cost_growth": a["cost_growth"], "deferral_years": a["deferral_years"], "agreed_poles": target,
            "agreed_cost": round(target * average, 2),
            "agreed_value": round(worth(target * average, a["deferral_years"]), 2),
            **{f"{k}_poles": v[0] for k, v in total.items()}, **{f"{k}_value": round(v[1], 2) for k, v in total.items()}})
    write("signed_poles.csv", rows, list(rows[0]))
    write("signed_quarters.csv", quarters, list(quarters[0]))


def write_late(w: Workspace, orders: list[dict], columns: list[str]) -> None:
    used = w.ledger_rows("used")
    booked = [r["order_id"] for r in used if r["booked"]]
    open_period = [r["order_id"] for r in used if not r["booked"]]
    back = set(rng.sample(booked, 28)) | set(rng.sample(open_period, 12))
    late = [o | {"state": "open", "new_date": "", "changed_date": (REVIEW - timedelta(days=rng.randint(0, 2))).isoformat()}
            if o["order_id"] in back else o for o in orders]
    write("work_orders_late.csv", late, columns)


if __name__ == "__main__":
    main()
