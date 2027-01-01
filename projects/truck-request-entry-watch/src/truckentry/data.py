"""Makes every request, list and PDF from a fixed seed. All of it is made up."""

import json
import random
import sys
from datetime import date, timedelta
from pathlib import Path

from reportlab.pdfgen import canvas

from . import vin as vins
from .forms import C_NEW, LAYOUTS, PAGE, SIZE, TITLES

BROKERS = "ABCDEF"
LETTER_BROKERS = "EF"
PAST_PER_BROKER = 20
WEEKS = 6
PER_WEEK = 4
STREAM_START = date(2027, 1, 4)
CHANGED_BROKER = "C"
CHANGE_DAY = STREAM_START + timedelta(weeks=2)

_MAKES = ("Ostrel", "Brannock", "Kestwick", "Veldon")
_FIRST = ("Quillbrook", "Marrowfield", "Tessaly", "Ardenmoor", "Fennick", "Holloway Ridge", "Pellham", "Saltmarsh",
          "Verrick", "Wendlecombe", "Orrin Vale", "Brisco")
_SECOND = ("Hauling", "Freight", "Cartage", "Logistics")

# Slips a broker makes while typing, placed by position among the 20 past requests of each broker.
_PAST_SLIPS = {
    ("A", 3): "vin_typo", ("A", 9): "no_value", ("A", 14): "vin_twin",
    ("B", 5): "year_typo", ("B", 11): "vin_typo", ("B", 16): "policy_typo",
    ("C", 7): "value_typo", ("C", 12): "no_start",
    ("D", 2): "vin_typo", ("D", 10): "policy_typo", ("D", 17): "no_value",
    ("E", 4): "vin_typo", ("E", 8): "vin_twin", ("E", 13): "no_start", ("E", 18): "value_typo",
    ("F", 6): "no_value", ("F", 15): "year_typo",
}


def _vin(rng: random.Random, need: str = "") -> str:
    while True:
        body = "".join(rng.choice(vins.ALLOWED) for _ in range(13))
        raw = "9ZT" + body[:5] + "0" + body[5:]
        number = raw[:8] + vins.check_digit(raw) + raw[9:]
        if not need or any(c in need for c in number[9:]):
            return number


def _typed_wrong(rng: random.Random, number: str, twin: bool) -> str:
    spots = [i for i, c in enumerate(number) if i > 8 and (not twin or c in "BKS2")]
    while True:
        i = rng.choice(spots)
        pool = "BKS2" if twin else vins.ALLOWED
        other = rng.choice([c for c in pool if c != number[i]])
        typed = number[:i] + other + number[i + 1:]
        if vins.is_valid(typed) == twin:
            return typed


def _request(rng, fleets, rid, broker, received, slip):
    policy, company = rng.choice(fleets)
    year = rng.randint(2019, 2027)
    right = {
        "policy": policy,
        "company": company,
        "vin": _vin(rng, "BKS2" if slip == "vin_twin" else ""),
        "year": year,
        "make": rng.choice(_MAKES),
        "value": rng.randrange(380, 2000, 5) * 100,
        "start_date": (received + timedelta(days=0 if rng.random() < 0.1 else rng.randint(3, 30))).isoformat(),
    }
    if slip == "policy_typo":
        right["value"] = 38_000 + right["value"] % 100_000
    says = dict(right)
    if slip == "vin_typo":
        says["vin"] = _typed_wrong(rng, right["vin"], twin=False)
    elif slip == "vin_twin":
        says["vin"] = _typed_wrong(rng, right["vin"], twin=True)
    elif slip == "year_typo":
        says["year"] = year - 1
    elif slip == "policy_typo":
        says["policy"] = policy[:-1] + str((int(policy[-1]) + 5) % 10)
    elif slip == "value_typo":
        hundreds = f"{right['value'] // 100:04d}"
        swapped = int(hundreds[1] + hundreds[0] + hundreds[2:]) * 100
        says["value"] = swapped if swapped != right["value"] else right["value"] - 10000
    elif slip == "no_value":
        says["value"] = None
    elif slip == "no_start":
        says["start_date"] = None
    return {"id": rid, "ref": f"{broker}-{rid[2:]}", "broker": broker, "received": received.isoformat(),
            "kind": "new", "layout": broker if broker in LAYOUTS else "letter", "says": says, "right": right,
            "slip": slip}


def generate(seed: int = 7) -> dict:
    rng = random.Random(seed)
    names = [f"{a} {b}" for a in _FIRST for b in _SECOND]
    rng.shuffle(names)
    # Policy numbers end in different digits so that a mistyped one matches no other fleet.
    fleets = [(f"CT-{41000 + 13 * i * 10 + 1}", names[i]) for i in range(30)]

    past = []
    first = date(2026, 10, 1)
    for n in range(PAST_PER_BROKER):
        for b, broker in enumerate(BROKERS):
            rid = f"R-{1001 + len(past)}"
            received = first + timedelta(days=n * 4 + b % 4)
            past.append(_request(rng, fleets, rid, broker, received, _PAST_SLIPS.get((broker, n + 1), "")))

    stream = []
    for week in range(WEEKS):
        for slot in range(PER_WEEK):
            for broker in BROKERS:
                rid = f"R-{2001 + len(stream)}"
                received = STREAM_START + timedelta(weeks=week, days=slot)
                slip = {(1, 1, "A"): "vin_typo", (2, 0, "E"): "no_value", (4, 2, "B"): "vin_twin",
                        (3, 3, "D"): "value_typo"}.get((week, slot, broker), "")
                item = _request(rng, fleets, rid, broker, received, slip)
                if broker == CHANGED_BROKER and received >= CHANGE_DAY:
                    item["layout"] = "C_new"
                stream.append(item)
    stream = _repeats(stream)

    every = past + [r for r in stream if r["kind"] == "new"]
    vehicles = {r["right"]["vin"]: {"year": r["right"]["year"], "make": r["right"]["make"]} for r in every}
    return {"past": past, "stream": stream, "vehicles": vehicles, "policies": dict(fleets)}


def _repeats(stream: list) -> list:
    """The broker sends some requests again, unchanged or corrected, two days later."""
    out = list(stream)
    plan = {"resend": (("A", 2), ("B", 9), ("D", 5), ("A", 13)), "correction": (("B", 3), ("D", 11), ("A", 18))}
    for kind, picks in plan.items():
        for broker, nth in picks:
            source = [r for r in stream if r["broker"] == broker and not r["slip"]][nth]
            again = json.loads(json.dumps(source))
            again["kind"] = kind
            again["id"] = f"{source['id']}-{kind}"
            again["received"] = (date.fromisoformat(source["received"]) + timedelta(days=2)).isoformat()
            if kind == "correction":
                for part in ("says", "right"):
                    again[part]["value"] = source["right"]["value"] + 2500
            out.insert(next((i for i, r in enumerate(out) if r["received"] > again["received"]), len(out)), again)
    return out


def _us(value) -> str:
    return date.fromisoformat(value).strftime("%m/%d/%Y")


def shown(field: str, value) -> str:
    if value is None or value == "":
        return ""
    if field == "value":
        return f"${value:,}"
    if field in ("start_date", "signed"):
        return _us(value)
    return str(value)


def _long(value: str) -> str:
    d = date.fromisoformat(value)
    return f"{d:%B} {d.day}, {d.year}"


def letter_lines(item: dict) -> list[str]:
    says, rng = item["says"], random.Random(item["ref"])
    sent = date.fromisoformat(item["received"])
    start = says["start_date"]
    if start is None:
        when = "We will confirm the date cover should begin once the unit is delivered."
    else:
        s = date.fromisoformat(start)
        gap = (s - sent).days
        choices = [f"Please have cover begin on {_long(start)}.", f"They want it insured from {s:%B} {s.day}."]
        if gap == 0:
            choices = ["It goes on the road today, so cover has to start today."]
        elif gap <= 20:
            choices.append(f"Cover should start {gap} days from the date of this letter.")
        when = rng.choice(choices)
    value = says["value"]
    if value is None:
        worth = "The figure to insure it for is still being agreed, so I will send that separately."
    else:
        bought = value - rng.randrange(20, 90) * 100
        worth = rng.choice([
            f"Please put it on at a stated value of ${value:,}.",
            f"They paid ${bought:,} for it, but with the fitted equipment it should be insured for ${value:,}.",
            f"Value for the schedule: ${value:,}.",
        ])
    unit = rng.choice([
        f"The unit is a {says['year']} {says['make']}, VIN {says['vin']}.",
        f"It is a {says['make']} (model year {says['year']}) with vehicle number {says['vin']}.",
        f"Details: VIN {says['vin']}; make {says['make']}; year {says['year']}.",
    ])
    who = rng.choice([
        f"Our client {says['company']} has taken on another truck and needs it added to policy {says['policy']}.",
        f"Could you add one truck to policy {says['policy']} for {says['company']}?",
        f"{says['company']} (policy {says['policy']}) bought another tractor last week.",
    ])
    body = [who, unit, worth, when]
    if rng.random() < 0.4:
        body.append("Their old trailer stays on cover as before, nothing changes there.")
    sign = "Regards, the desk at Broker " + item["broker"]
    return [_long(item["received"]), "Hello,", *body, "Thank you.", sign]


def _wrap(text: str, width: int = 66) -> list[str]:
    lines, line = [], ""
    for word in text.split():
        if line and len(line) + len(word) + 1 > width:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    return [*lines, line]


def write_pdf(item: dict, path: Path) -> None:
    width, height = PAGE
    pdf = canvas.Canvas(str(path), pagesize=PAGE, invariant=1)

    def put(x, top, text, bold=False, size=SIZE):
        pdf.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        pdf.drawString(x, height - top - size * 0.8, text)

    put(40, 40, f"Broker {item['broker']}  (made up)", bold=True, size=13)
    if item["layout"] == "letter":
        top = 80
        for paragraph in letter_lines(item):
            for line in _wrap(paragraph):
                put(40, top, line)
                top += 15
            top += 8
    else:
        layout = C_NEW if item["layout"] == "C_new" else LAYOUTS[item["layout"]]
        put(40, 70, TITLES[item["layout"][0]], bold=True, size=11)
        values = item["says"] | {"signed": item["received"]}
        for field, (label, lx, ly, vx, vy, _) in layout.items():
            put(lx, ly, label, bold=True)
            put(vx, vy, shown(field, values[field]))
        put(40, 470, f"Broker reference {item['ref']}", size=8)
    pdf.showPage()
    pdf.save()


def build(folder: Path) -> dict:
    folder.mkdir(parents=True, exist_ok=True)
    world = generate()
    for item in world["past"] + world["stream"]:
        write_pdf(item, folder / f"{item['id']}.pdf")
    (folder / "world.json").write_text(json.dumps(world))
    return world


if __name__ == "__main__":
    build(Path(sys.argv[1]))
