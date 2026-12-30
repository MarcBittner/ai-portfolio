"""Money and date rules for folding an acquired business's contracts into ours. All data is made up."""
from datetime import date, timedelta

AS_OF = date(2027, 1, 4)
YEAR_END = date(2027, 12, 31)
BUDGET = {"opex": 700_000, "capex": 90_000}
CAPEX_PLANNED = [("Branch network refresh", 52_000), ("Laptop replacement cycle", 30_000)]
FREEZES = [(date(2027, 5, 31), date(2027, 6, 27), "peak inspection month"), (date(2027, 12, 20), YEAR_END, "year-end close")]

# id: (service, vendor, kind, yearly cost, seat price for one more user per year, one-time cost to move onto it)
OURS = {
    "fsm": ("Field service scheduling", "Dispatchly", "software", 118_000, 780, 9_000),
    "erp": ("Accounting and job costing", "Ledgerstone", "software", 96_000, 1_100, 14_000),
    "m365": ("Email, files and sign-in", "Microsoft 365", "software", 61_000, 310, 3_500),
    "phone": ("Phones", "Cloudline Voice", "telecom", 44_000, 240, 4_000),
    "cloud": ("Cloud hosting", "AWS", "cloud", 132_000, 0, 6_000),
    "msp": ("Help desk after hours", "Northbeam Managed IT", "services", 72_000, 360, 1_500),
}

# id: (business, matches ours, vendor, kind, yearly cost, next renewal, notice days, people who would move)
THEIRS = {
    "r-fsm": ("redwood", "fsm", "JobTrail", "software", 38_400, date(2027, 4, 1), 60, 34),
    "r-erp": ("redwood", "erp", "SmallBooks Pro", "software", 9_600, date(2027, 2, 15), 30, 4),
    "r-m365": ("redwood", "m365", "Google Workspace", "software", 12_100, date(2027, 7, 1), 30, 41),
    "r-phone": ("redwood", "phone", "Copper PBX", "telecom", 21_600, date(2027, 9, 1), 90, 41),
    "r-msp": ("redwood", "msp", "Hillside IT", "services", 54_000, date(2027, 3, 1), 60, 41),
    "s-fsm": ("summit", "fsm", "Paper boards + CrewCal", "software", 7_800, date(2027, 8, 1), 30, 19),
    "s-erp": ("summit", "erp", "Ledger Classic server", "software", 16_500, date(2027, 6, 1), 90, 3),
    "s-phone": ("summit", "phone", "Metro Trunk Lines", "telecom", 28_800, date(2027, 1, 20), 30, 22),
    "s-cloud": ("summit", "cloud", "Closet server colo", "cloud", 24_000, date(2027, 5, 1), 90, 0),
    "s-msp": ("summit", "msp", "Del's Computer Repair", "services", 18_000, date(2027, 11, 1), 30, 22),
}
BUSINESSES = {"redwood": "Redwood Alarm Co.", "summit": "Summit Sprinkler Works"}


class Refused(ValueError):
    pass


def next_year(d):
    return d.replace(year=d.year + 1, day=28 if (d.month, d.day) == (2, 29) else d.day)


def terms(line):
    """The last day to give notice, and the date the contract ends if notice goes out today."""
    renewal, notice = line[5], timedelta(days=line[6])
    deadline = renewal - notice
    return (deadline, renewal) if deadline >= AS_OF else (next_year(renewal) - notice, next_year(renewal))


def share_of_year(start):
    return max(0, (YEAR_END - start).days + 1) / 365


def freeze_on(d):
    return next((why for a, b, why in FREEZES if a <= d <= b), None)


def suggested_move(end):
    d = max(AS_OF + timedelta(days=14), end - timedelta(days=21))
    d = min(d, end)
    while freeze_on(d) or d.weekday() > 3:
        d -= timedelta(days=1)
    return d


def plan(businesses, choices):
    """choices: {line id: {"action": "retire"|"keep"|"undecided", "move": date|None}}"""
    unknown = [b for b in businesses if b not in BUSINESSES]
    if unknown:
        raise Refused(f"businesses: unknown business '{unknown[0]}'")
    lines = {k: v for k, v in THEIRS.items() if v[0] in businesses}
    stray = [k for k in choices if k not in lines]
    if stray:
        raise Refused(f"choices: '{stray[0]}' is not a contract of a chosen business")

    opex = sum(o[3] for o in OURS.values()) + sum(v[4] for v in lines.values())
    capex = sum(c for _, c in CAPEX_PLANNED)
    rows, run_rate, moves = [], 0, []
    for key, line in lines.items():
        business, ours_id, vendor, kind, cost, renewal, notice, people = line
        service, our_vendor, _, _, seat, one_time = OURS[ours_id]
        choice = choices.get(key) or {}
        action = choice.get("action", "undecided")
        deadline, end = terms(line)
        move = choice.get("move") or suggested_move(end)
        row = {"id": key, "business": BUSINESSES[business], "service": service, "vendor": vendor, "ours": our_vendor, "kind": kind,
               "cost": cost, "renewal": renewal.isoformat(), "notice_days": notice, "people": people, "action": action,
               "deadline": deadline.isoformat(), "days_left": (deadline - AS_OF).days, "ends": end.isoformat(),
               "missed": end != renewal, "move": move.isoformat(), "problem": None, "opex_change": 0, "capex_change": 0}
        if action == "retire":
            if move < AS_OF:
                row["problem"] = "The move date is in the past."
            elif move > end:
                row["problem"] = f"The old contract ends {end:%b %d, %Y}, before this move. People would have no {service.lower()}."
            elif freeze_on(move):
                row["problem"] = f"No changes during {freeze_on(move)}."
            if not row["problem"]:
                saved = cost * share_of_year(end)
                seats = people * seat
                row["opex_change"] = round(seats * share_of_year(move) - saved)
                row["capex_change"] = one_time if move <= YEAR_END else 0
                run_rate += cost - seats
                moves.append(row)
        opex += row["opex_change"]
        capex += row["capex_change"]
        rows.append(row)

    weeks = {}
    for r in moves:
        weeks.setdefault(date.fromisoformat(r["move"]).isocalendar()[:2], []).append(r)
    clashes = [", ".join(f"{r['service'].lower()} ({r['business']})" for r in same) for same in weeks.values() if len(same) > 1]
    rows.sort(key=lambda r: r["deadline"])
    out = {"as_of": AS_OF.isoformat(), "rows": rows, "clashes": clashes, "run_rate_saving": run_rate,
           "budget": {k: {"budget": BUDGET[k], "forecast": v, "left": BUDGET[k] - v} for k, v in (("opex", opex), ("capex", capex))}}
    out["report"] = report(out, businesses)
    return out


def money(n):
    return f"-${-n:,}" if n < 0 else f"${n:,}"


def report(p, businesses):
    names = " and ".join(BUSINESSES[b] for b in BUSINESSES if b in businesses) or "no acquired business"
    lines = [f"Technology fold-in: {names}. As of {p['as_of']}.", ""]
    for kind, label in (("opex", "Operating spend"), ("capex", "Capital spend")):
        b = p["budget"][kind]
        lines.append(f"{label}: forecast {money(b['forecast'])} against {money(b['budget'])}, "
                     + (f"{money(b['left'])} under." if b["left"] >= 0 else f"{money(-b['left'])} OVER."))
    lines.append(f"Saving in a full year from the moves chosen: {money(p['run_rate_saving'])}.")
    open_rows = [r for r in p["rows"] if r["action"] == "undecided"]
    if open_rows:
        lines += ["", "Decisions needed, soonest first:"]
        lines += [f"- {r['deadline']} ({r['days_left']} days): {r['vendor']}, {r['service'].lower()}, {money(r['cost'])} a year" for r in open_rows]
    done = [r for r in p["rows"] if r["action"] == "retire" and not r["problem"]]
    if done:
        lines += ["", "Moves planned:"]
        lines += [f"- {r['move']}: {r['vendor']} to {r['ours']}; notice by {r['deadline']}" for r in sorted(done, key=lambda r: r["move"])]
    risks = [f"- {r['vendor']}: {r['problem']}" for r in p["rows"] if r["problem"]]
    risks += [f"- {r['vendor']}: notice date has passed, it renews and ends {r['ends']}" for r in p["rows"] if r["missed"]]
    risks += [f"- Two or more moves in one week for one small team: {c}" for c in p["clashes"]]
    if risks:
        lines += ["", "Risks:"] + risks
    return "\n".join(lines)
