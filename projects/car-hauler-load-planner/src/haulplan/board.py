"""What the page shows: the prepared day, its plans, one truck in detail, and the practice days."""

import csv
import io
import time
from datetime import date, timedelta
from functools import cache

from . import ask, check, search, usual
from .yard import direction, for_search, load, with_car

TRUCK = search.load_truck()
PARTS = load("parts.json")
NAMES = {"front": ("front axle", "carries"), "middle": ("middle axles", "carry"), "rear": ("rear axles", "carry")}
LEAVES_YARD = 6 * 60 + 30


class Refused(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status, self.message = status, message


@cache
def choices():
    return {c["key"]: c for c in load("choices.json")}


@cache
def prepared():
    return load("yard.json")


def yard_for(choice):
    return with_car(prepared(), choices()[choice]["car"] if choice != "none" else None)


def day_word(day, value):
    today, then = date.fromisoformat(day), date.fromisoformat(value)
    if then == today:
        return "today"
    if then == today - timedelta(days=1):
        return "yesterday"
    return f"{then:%A}" if then > today else f"last {then:%A}"


def car_name(yard, car):
    return f"the {car['kind']} for Dealer {car['dealer']}, promised for {day_word(yard['date'], car['promised'])}"


def clock(minutes):
    hour, minute = divmod(minutes, 60)
    return f"{(hour - 1) % 12 + 1}:{minute:02} {'AM' if hour % 24 < 12 else 'PM'}"


def arrival(yard, stops, index):
    """When the truck gets to its stop number `index`."""
    drive = search.drive_minutes(yard["dealers"][stops[index]]["miles"], TRUCK)
    pause = TRUCK["break_minutes"] if drive > TRUCK["break_after_minutes"] else 0
    return clock(LEAVES_YARD + drive + pause + TRUCK["stop_minutes"] * index)


def _reason(yard, car, found):
    rule, excess = found["rule"], found["excess"]
    one = {
        "order": f"The {car['kind']} fits the truck only where a car for an earlier dealer is stuck behind it. "
                 "That is so in every order of these cars.",
        "gross": f"The truck and its cars would weigh {excess or 0:,} pounds more than "
                 f"{TRUCK['limit']['gross']:,} pounds.",
        "places": "All nine places are taken.",
        "tall": f"In every order a car is at least {excess} inches too high for its place.",
        "long": f"In every order a car is at least {excess} inches too long for its place.",
        "place_weight": f"In every order a car is at least {excess or 0:,} pounds too heavy for its place.",
        "far": "The last dealer is too far for one day of driving.",
    }
    if rule in NAMES:
        name, verb = NAMES[rule]
        return f"In every order of these cars the {name} {verb} at least {excess:,} pounds too much."
    if rule in one:
        return one[rule]
    words = {"order": "no car stuck behind a later dealer's car", "rear": "weight on the rear axles",
             "middle": "weight on the middle axles", "front": "weight on the front axle",
             "place_weight": "weight per place", "tall": "height per place", "long": "length per place"}
    if "+" in rule:
        return f"Two limits stop it together: {' and '.join(words[r] for r in rule.split('+'))}."
    return "Several rules at once stop it."


@cache
def shown(choice):
    """The plan on the screen for one choice: the prepared plan, with the live answer on the truck asked."""
    saved = load(f"days/{'day' if choice == 'none' else choice}.json")
    plan = [dict(t) for t in saved["plan"]]
    yard = yard_for(choice)
    answer = None
    if choice != "none":
        picked = choices()[choice]
        base = {t["truck"]: t["places"] for t in load("days/day.json")["plan"]}
        car = picked["car"]
        found = ask.answer(prepared(), base[picked["truck"]], car, TRUCK)
        by_id = {c["id"]: c for c in yard["cars"]}
        if found["fits"]:
            moved = [f"the {by_id[s]['kind']} to place {next(p for p, i in found['places'].items() if i == s)}"
                     for s in found["moved"]]
            count = {0: "with no car moved", 1: "after one car moves", 2: "after two cars move"}.get(
                len(moved), f"after {len(moved)} cars move")
            text = f"Yes. Truck {picked['truck']} takes {car_name(yard, car)}, {count}"
            text += f": {' and '.join(moved)}." if moved else "."
        else:
            text = f"No. {_reason(yard, car, found)}"
            if found["leave"]:
                text += f" Leave out {car_name(yard, by_id[found['leave']])}, and it fits."
            text += " The plan below does that." if found["leave"] else ""
        if found.get("places"):
            for entry in plan:
                if entry["truck"] == picked["truck"]:
                    entry["places"] = found["places"]
        answer = {"fits": found["fits"], "text": text, "truck": picked["truck"],
                  "moved": found.get("moved", []), "left": found.get("leave")}
    result = check.check(yard, plan)
    if result["problems"]:
        raise Refused(422, "The checking program found a fault, so no plan is shown: " + result["problems"][0])
    return {"yard": yard, "plan": plan, "result": result, "answer": answer, "proven": saved["proven"]}


def _late_why(yard, late):
    by_id = {c["id"]: c for c in yard["cars"]}
    hold = sum(by_id[s]["hold"] for s in late)
    closed = sum(not by_id[s]["hold"] and not yard["dealers"][by_id[s]["dealer"]]["open"] for s in late)
    room = len(late) - hold - closed
    parts = [f"{n} {what}" for n, what in ((hold, "on hold"), (closed, "for a dealer that takes nothing today"),
                                          (room, "with no room or weight left")) if n]
    return "Late means promised for today or earlier and still in the yard: " + ", ".join(parts) + "."


def plural(count, word):
    return f"{count} {word}{'' if count == 1 else 's'}"


def plan_view(choice):
    now = shown(choice)
    yard, result = now["yard"], now["result"]
    theirs_plan, _, _ = usual.plan(yard, PARTS, TRUCK)
    theirs = check.check(yard, theirs_plan)
    extra = theirs["cost"] - result["cost"]
    money = "at the same cost" if not extra else f"and ${abs(extra):,} {'more' if extra > 0 else 'less'}"
    headline = (f"{plural(len(now['plan']), 'truck')} take {plural(result['cars'], 'car')}. "
                f"{plural(len(result['late']), 'car')} will be late. "
                f"The usual way: {len(theirs['late'])} late, {money}.")
    trucks = []
    for entry in now["plan"]:
        sums = result["loads"][entry["truck"]]
        stops = sums["stops"]
        trucks.append({
            "truck": entry["truck"],
            "way": yard["dealers"][stops[0]]["direction"],
            "dealers": stops,
            "cars": sums["cars"],
            "arrives": arrival(yard, stops, len(stops) - 1),
            "places": entry["places"],
        })
    used = {t["truck"] for t in trucks}
    idle = [f"Truck {t['id']} {'stays in the yard' if t['ready'] else 'is in the workshop'}."
            for t in yard["trucks"] if t["id"] not in used]
    return {
        "choice": choice,
        "headline": headline,
        "answer": now["answer"],
        "late_why": _late_why(yard, result["late"]),
        "best": "No better plan exists." if now["proven"] else "Best plan found in 60 seconds.",
        "trucks": trucks,
        "idle": idle,
    }


def truck_view(choice, number):
    now = shown(choice)
    yard = now["yard"]
    entry = next((t for t in now["plan"] if t["truck"] == number), None)
    if entry is None:
        raise Refused(404, f"Truck {number} has no load in this plan.")
    by_id = {c["id"]: c for c in yard["cars"]}
    cars = [by_id[stock] for stock in entry["places"].values()]
    begun = time.perf_counter()
    found = search.solve(for_search(yard, cars), TRUCK)
    sums = check.check(yard, [entry])["loads"][number]
    if found is None or sums["problems"]:
        raise Refused(422, "The checking program found a fault, so this load is not shown.")
    seconds = time.perf_counter() - begun
    stops = sums["stops"]
    places = []
    for spec in TRUCK["places"]:
        stock = entry["places"].get(str(spec["place"]))
        car = by_id[stock] if stock else None
        places.append({"place": spec["place"], "deck": spec["deck"], "car": car and {
            "stock": car["id"], "kind": car["kind"], "dealer": car["dealer"],
            "stop": "ABC"[stops.index(car["dealer"])], "promised": day_word(yard["date"], car["promised"]),
            "moved": bool(now["answer"]) and car["id"] in now["answer"]["moved"],
            "added": choice != "none" and car["id"] == choices()[choice]["car"]["id"],
        }})
    return {
        "truck": number,
        "way": yard["dealers"][stops[0]]["direction"],
        "places": places,
        "weight": {"is": sums["total"], "limit": TRUCK["limit"]["gross"]},
        "axles": [{"name": NAMES[a][0], "is": sums["axles"][a], "limit": TRUCK["limit"][a]} for a in search.AXLES],
        "stops": [{"stop": "ABC"[i], "dealer": d, "arrives": arrival(yard, stops, i),
                   "places": sorted(p["place"] for p in places if p["car"] and p["car"]["dealer"] == d)}
                  for i, d in enumerate(stops)],
        "checked": f"Checked just now in {max(seconds, 0.001):.3f} seconds: within the limits checked here.",
    }


def sheets(choice, loads):
    """One load sheet a truck, only after the checking program has passed what the browser sent."""
    now = shown(choice)
    yard = now["yard"]
    result = check.check(yard, loads)
    if result["problems"]:
        raise Refused(422, "Not approved. " + " ".join(result["problems"][:3]))
    sent = {t["truck"]: t["places"] for t in loads}
    if sent != {t["truck"]: t["places"] for t in now["plan"]}:
        raise Refused(409, "Not approved. These are not the loads on the screen. Press Plan today's trucks again.")
    by_id = {c["id"]: c for c in yard["cars"]}
    out = []
    for entry in now["plan"]:
        number = entry["truck"]
        sums = result["loads"][number]
        text = io.StringIO()
        rows = csv.writer(text)
        rows.writerow(["Load sheet", f"Truck {number}", yard["date"], "made-up data"])
        rows.writerow(["Whole weight, pounds", sums["total"]])
        for axle in search.AXLES:
            rows.writerow([f"Weight on {NAMES[axle][0]}, pounds", sums["axles"][axle]])
        rows.writerow(["Hold each car at front and rear with at least two tiedowns."])
        rows.writerow(["Place", "Deck", "Car", "Kind", "Dealer", "Stop", "Unload about"])
        for spot in sorted(entry["places"], key=int):
            car = by_id[entry["places"][spot]]
            index = sums["stops"].index(car["dealer"])
            rows.writerow([spot, TRUCK["places"][int(spot) - 1]["deck"], car["id"], car["kind"],
                           car["dealer"], "ABC"[index], arrival(yard, sums["stops"], index)])
        out.append({"truck": number, "file": f"load-sheet-truck-{number}.csv", "csv": text.getvalue()})
    return out


@cache
def practice():
    days = sorted((search.DATA / "days").glob("practice_*.json"))
    late = usual_late = no_better = counted = refused = 0
    for path in days:
        saved = load(f"days/{path.name}")
        yard = saved["yard"]
        ours = check.check(yard, saved["plan"])
        theirs_plan, loads, no_order = usual.plan(yard, PARTS, TRUCK)
        theirs = check.check(yard, theirs_plan)
        if ours["problems"] or theirs["problems"]:
            raise Refused(422, "The checking program found a fault in a practice day.")
        late += len(ours["late"])
        usual_late += len(theirs["late"])
        no_better += len(ours["late"]) >= len(theirs["late"])
        counted += loads
        refused += no_order
    return {"days": len(days), "late": late, "usual_late": usual_late, "no_better": no_better,
            "loads": counted, "refused": refused}


def yard_view():
    yard = prepared()
    day = date.fromisoformat(yard["date"])
    ready = [c for c in yard["cars"] if not c["hold"]]
    labels = {"none": "None"}
    for key, choice in choices().items():
        car = choice["car"]
        article = "An" if car["kind"][0] in "aeiou" else "A"
        labels[key] = f"{article} {car['kind']} for Dealer {car['dealer']}"
    return {
        "date": f"{day:%A, %B} {day.day}, {day.year}",
        "cars": len(ready),
        "on_hold": len(yard["cars"]) - len(ready),
        "trucks": sum(t["ready"] for t in yard["trucks"]),
        "choices": [{"key": k, "label": v} for k, v in labels.items()],
        "list": [{"stock": c["id"], "kind": c["kind"], "dealer": c["dealer"],
                  "direction": direction(yard, c), "promised": day_word(yard["date"], c["promised"]),
                  "days": c["days_in_yard"], "hold": c["hold"],
                  "open": yard["dealers"][c["dealer"]]["open"]} for c in yard["cars"]],
    }
