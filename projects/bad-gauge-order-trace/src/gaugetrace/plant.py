"""The made-up plant: half a year of tests, gauge moves, check readings, orders and shipments.

Writes the raw files as the plant's systems would hand them over, plus truth.csv with the true
error of every reading, which only the tests read.
"""

import csv
import random
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

PLANT_ZONE = ZoneInfo("America/Chicago")
UTC = ZoneInfo("UTC")
STANDS = [f"T{i}" for i in range(1, 7)]
HOME = {s: f"RG-0{i}" for i, s in enumerate(STANDS, 1)}
SPARE = "RG-07"
SUSPECT, SUSPECT_STAND = "RG-03", "T3"
BASELINE_FROM = date(2026, 1, 5)
LAST_GOOD = date(2026, 6, 30)
PERIOD_FROM, PERIOD_TO = date(2026, 7, 1), date(2026, 12, 28)
FOUND_ON = date(2026, 12, 29)
TODAY = date(2027, 1, 4)
LOW, UNCERTAINTY = 0.30, 0.02
TRUE_START = date(2026, 8, 17)
# The week in which the clocks went back and one test computer did not.
STALE_CLOCK = (date(2026, 11, 2), date(2026, 11, 6))
PSI_PER_BAR = 14.5037738
BAR_STANDS = {"T2", "T5"}
MODELS = {  # unit, range, limit as % of range
    "P100": ("psi", 100, 0.25), "P300": ("psi", 300, 0.5), "P1000": ("psi", 1000, 1.0),
    "B10": ("bar", 10, 0.5), "B25": ("bar", 25, 0.25), "B60": ("bar", 60, 1.0),
}
MODEL_WEIGHTS = [10, 25, 13, 25, 12, 15]
CHECK_NOMINAL_PSI = 100.0


def at(day: date, hour: int, minute: int = 0) -> datetime:
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=PLANT_ZONE)


# gauge, stand, from, to (plant time). RG-03 is lent to T5 for eight days while RG-05 is away,
# and leaves T3 for a day in November.
END = at(date(2027, 2, 1), 6)
GAUGE_LOG = [
    *[(HOME[s], s, at(BASELINE_FROM, 5), END) for s in ("T1", "T2", "T4", "T6")],
    ("RG-03", "T3", at(BASELINE_FROM, 5), at(date(2026, 9, 8), 6)),
    (SPARE, "T3", at(date(2026, 9, 8), 6), at(date(2026, 9, 16), 6)),
    ("RG-03", "T3", at(date(2026, 9, 16), 6), at(date(2026, 11, 4), 8)),
    (SPARE, "T3", at(date(2026, 11, 4), 8), at(date(2026, 11, 5), 6)),
    ("RG-03", "T3", at(date(2026, 11, 5), 6), END),
    ("RG-05", "T5", at(BASELINE_FROM, 5), at(date(2026, 9, 8), 6)),
    ("RG-03", "T5", at(date(2026, 9, 8), 6), at(date(2026, 9, 16), 6)),
    ("RG-05", "T5", at(date(2026, 9, 16), 6), END),
]


def gauge_on(stand: str, when: datetime) -> str:
    return next(g for g, s, a, b in GAUGE_LOG if s == stand and a <= when < b)


def workdays(first: date, last: date) -> list[date]:
    days = (first + timedelta(n) for n in range((last - first).days + 1))
    return [d for d in days if d.weekday() < 5]


def reads_low(gauge: str, day: date) -> float:
    """How far the doubted gauge truly read low on a day, % of reading. It crept."""
    if gauge != SUSPECT or day < TRUE_START:
        return 0.0
    return LOW * min(1.0, (day - TRUE_START).days / (PERIOD_TO - TRUE_START).days)


def write(path: Path, header: list[str], rows: list) -> None:
    with path.open("w", newline="") as f:
        out = csv.writer(f)
        out.writerow(header)
        out.writerows(rows)


def generate(folder: Path, seed: int = 20260104) -> None:
    rng = random.Random(seed)
    folder.mkdir(parents=True, exist_ok=True)
    readings, truth, serials = [], [], []
    orders, order_lines, shipments, shipment_lines, returns = [], [], [], [], []
    test_no = serial_no = order_no = shipment_no = 0
    true_of: dict[str, dict] = {}

    def run_test(serial, model, stand, when, error, points=(50, 100)) -> bool:
        """One test on one stand; true when the instrument passed."""
        nonlocal test_no
        test_no += 1
        test_id = f"TR-{test_no:06d}"
        unit, full, limit = MODELS[model]
        shown = "bar" if stand in BAR_STANDS else unit
        factor = 1.0 if shown == unit else (PSI_PER_BAR if shown == "psi" else 1 / PSI_PER_BAR)
        low = reads_low(gauge_on(stand, when), when.date())
        stamp = when.replace(tzinfo=None)
        if stand == SUSPECT_STAND and STALE_CLOCK[0] <= when.date() <= STALE_CLOCK[1]:
            stamp += timedelta(hours=1)
        received = when.astimezone(UTC) + timedelta(seconds=rng.randint(20, 90))
        rows, passed = [], True
        for point in points:
            pressure = full * point / 100
            true_error = error[point]
            noise = rng.uniform(-0.015, 0.015)
            device = pressure + true_error * full / 100
            gauge = pressure * (1 - low / 100) + noise * full / 100
            passed &= abs(device - gauge) / full * 100 <= limit
            rows.append([test_id, serial, stand, stamp.isoformat(" "), f"{received:%Y-%m-%d %H:%M:%S}",
                         point, shown, f"{gauge * factor:.6f}", f"{device * factor:.6f}"])
            truth.append([test_id, point, f"{true_error:.6f}"])
        readings.extend(rows)
        if rng.random() < 0.01:  # the test computer sends the same result again, hours later
            later = received + timedelta(hours=rng.randint(2, 20))
            readings.extend([[*r[:4], f"{later:%Y-%m-%d %H:%M:%S}", *r[5:]] for r in rows])
        return passed

    def true_errors(model) -> dict:
        limit = MODELS[model][2]
        bias = rng.gauss(0, 0.42 * limit)
        return {p: bias + rng.gauss(0, 0.1 * limit) for p in (50, 100)}

    def build_unit(model, stand, when) -> str:
        """Test a new instrument; adjust and test again until it passes."""
        nonlocal serial_no
        serial_no += 1
        serial = f"26-{serial_no:06d}"
        serials.append([serial, model])
        error = true_errors(model)
        minute = 0
        while not run_test(serial, model, stand, when + timedelta(minutes=minute), error):
            error = true_errors(model)
            minute += 3
        true_of[serial] = error
        return serial

    def ship(order, lines, day) -> None:
        nonlocal shipment_no
        if not lines:
            return
        shipment_no += 1
        shipment_id = f"SH-{shipment_no:05d}"
        delivered = day + timedelta(rng.choices([2, 3, 4, 6], [30, 40, 22, 8])[0])
        promised = day + timedelta(4)
        gone = day <= date(2026, 12, 31)  # otherwise it is planned and still in the building
        shipments.append([shipment_id, order, day if gone else "", promised,
                          delivered if gone and delivered <= TODAY else ""])
        shipment_lines.extend([shipment_id, serial, line] for serial, line in lines)

    customers = [(f"Customer {i:03d}", "distributor" if i % 10 < 3 else "end user") for i in range(1, 161)]
    wrong_number_due = True  # one dispatch on the doubted gauge is sure to carry a wrong order number
    came_back: list[tuple[date, str, str]] = []  # (ready for repair test, serial, model)
    # About 31 instruments a stand a day; a big order is worked off against the next days.
    ahead = dict.fromkeys(STANDS, 0)
    for day in workdays(PERIOD_FROM, PERIOD_TO):
        for stand in STANDS:
            clock, made = at(day, 7, rng.randint(0, 20)), ahead[stand]
            if day == date(2026, 11, 4):
                made = 0  # every stand has work on the morning the gauge is taken off T3
            while made < 31:
                order_no += 1
                order = f"SO-{order_no + 40000}"
                customer, kind = rng.choice(customers)
                stock = rng.random() < 0.07
                # A few dispatches carry an order number that the order book does not hold.
                unknown = rng.random() < 0.02
                if wrong_number_due and stand == SUSPECT_STAND and day >= date(2026, 10, 6):
                    unknown, stock, wrong_number_due = True, False, False
                if not stock and not unknown:
                    orders.append([order, customer, kind])
                built = []
                for line in range(1, 2 if rng.random() < 0.75 else 3):
                    model = rng.choices(list(MODELS), MODEL_WEIGHTS)[0]
                    qty = min(max(int(rng.lognormvariate(3.0, 0.7)), 2), 90)
                    if not stock and not unknown:
                        order_lines.append([order, line, model, qty])
                    for _ in range(qty):
                        clock += timedelta(seconds=rng.randint(45, 100))
                        serial = build_unit(model, stand, clock)
                        built.append((serial, line))
                        made += 1
                        # Some are tested again a few days later on another stand.
                        on_suspect = gauge_on(stand, clock) == SUSPECT
                        if rng.random() < (0.07 if on_suspect else 0.005):
                            other = rng.choice(["T1", "T2", "T4", "T6"])
                            points = (50,) if rng.random() < 0.2 else (50, 100)
                            run_test(serial, model, other, at(day + timedelta(1), 14, made % 60),
                                     true_of[serial], points)
                    due = [r for r in came_back if r[0] <= day and r[2] == model and not stock]
                    for entry in due[:2]:
                        came_back.remove(entry)
                        clock += timedelta(minutes=2)
                        error = true_errors(model)
                        while not run_test(entry[1], model, stand, clock, error):
                            error = true_errors(model)
                            clock += timedelta(minutes=3)
                        true_of[entry[1]] = error
                        built.append((entry[1], line))
                if stock:
                    continue
                # Some orders are built early and wait for the date the customer asked for.
                first = day + timedelta(rng.randint(30, 100) if rng.random() < 0.15 else rng.randint(3, 12))
                if rng.random() < 0.06 and len(built) > 3:
                    cut = len(built) // 2
                    ship(order, built[:cut], first)
                    ship(order, built[cut:], first + timedelta(rng.randint(5, 20)))
                else:
                    ship(order, built, first)
                if rng.random() < 0.12 and first + timedelta(30) < PERIOD_TO:
                    serial, _ = rng.choice(built[: len(built) // 2 or 1])  # gone with the first shipment
                    if not any(r[0] == serial for r in returns):
                        back = first + timedelta(rng.randint(15, 30))
                        returns.append([serial, back])
                        model = next(m for s, m in serials if s == serial)
                        came_back.append((back + timedelta(3), serial, model))
            ahead[stand] = made - 31

    checks = []
    offsets = {g: rng.gauss(0, 0.015) for g in [*HOME.values(), SPARE]}
    for day in workdays(BASELINE_FROM, PERIOD_TO):
        for stand in STANDS:
            when = at(day, 6, 30)
            gauge = gauge_on(stand, when)
            value = (CHECK_NOMINAL_PSI * (1 - reads_low(gauge, day) / 100)
                     + offsets[gauge] + rng.gauss(0, 0.03))
            unit = "bar" if stand in BAR_STANDS else "psi"
            value /= PSI_PER_BAR if unit == "bar" else 1
            checks.append([when.replace(tzinfo=None).isoformat(" "), stand, unit, f"{value:.6f}"])

    write(folder / "readings.csv", ["test_id", "serial", "stand", "local_time", "received_utc", "point_pct",
                                    "unit", "gauge_value", "device_value"], readings)
    write(folder / "check_readings.csv", ["local_time", "stand", "unit", "value"], checks)
    write(folder / "gauge_log.csv", ["gauge", "stand", "from_local", "to_local"],
          [[g, s, a.replace(tzinfo=None), b.replace(tzinfo=None)] for g, s, a, b in GAUGE_LOG])
    write(folder / "calibration.csv",
          ["gauge", "last_good_on", "found_on", "certificate", "low_pct_of_reading", "uncertainty_pct"],
          [[SUSPECT, LAST_GOOD, FOUND_ON, "CAL-2026-1229", LOW, UNCERTAINTY]])
    write(folder / "models.csv", ["model", "unit", "range_max", "limit_pct"],
          [[m, *v] for m, v in MODELS.items()])
    write(folder / "serials.csv", ["serial", "model"], serials)
    write(folder / "returns.csv", ["serial", "returned_on"], returns)
    write(folder / "orders.csv", ["order_no", "customer", "buyer_kind"], orders)
    write(folder / "order_lines.csv", ["order_no", "line_no", "model", "qty"], order_lines)
    write(folder / "shipments.csv", ["shipment_id", "order_no", "shipped_on", "promised_on", "delivered_on"], shipments)
    write(folder / "shipment_lines.csv", ["shipment_id", "serial", "line_no"], shipment_lines)
    write(folder / "truth.csv", ["test_id", "point_pct", "true_error_pct"], truth)
