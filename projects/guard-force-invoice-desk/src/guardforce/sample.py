"""One invented week: five posts on three sites, billed almost correctly."""
import csv
import io
from datetime import datetime, timedelta

from .tables import COLUMNS

MONDAY = datetime(2026, 12, 7)
GC, FP, FA = "guard_card", "firearm_permit", "first_aid"


def at(day: int, hhmm: str) -> datetime:
    h, m = hhmm.split(":")
    return MONDAY + timedelta(days=day, hours=int(h), minutes=int(m))


def t(d: datetime) -> str:
    return d.strftime("%Y-%m-%d %H:%M")


def text(name: str, rows: list) -> str:
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(COLUMNS[name])
    w.writerows(rows)
    return out.getvalue()


def shifts() -> list[dict]:
    out = []

    def add(day, start, length, post, officer, rate, kind="REG"):
        out.append({"day": day, "start": at(day, start), "end": at(day, start) + timedelta(hours=length), "post": post,
                    "officer": officer, "rate": rate, "type": kind, "amount": None})

    for d in range(7):
        weekend = 10 if d > 4 else 0
        for n, start in enumerate(("06:00", "14:00", "22:00"), start=1):
            add(d, start, 8, "LOBBY", 100 + weekend + n, 38)
            add(d, start, 8, "GATE", 200 + weekend + n, 52)
        if d < 5:
            add(d, "06:00", 8, "DOCK", 121, 36)
            add(d, "14:00", 8, "DOCK", 122, 36)
            add(d, "08:00", 8, "DESK", 141, 37)
        add(d, "22:00", 8, "PARK", 131 if d < 5 else 132, 36)
    for officer in (151, 152, 153):
        add(3, "17:00", 5, "DESK", officer, 55.5, "OT")
    return sorted(out, key=lambda s: (s["post"], s["start"], s["officer"]))


def sample() -> dict:
    rows, records = shifts(), []
    for s in rows:
        key = (s["post"], s["day"], s["start"].strftime("%H:%M"))
        jitter = (s["officer"] * 7 + s["day"] * 3) % 6
        clock = [(s["start"] - timedelta(minutes=jitter), s["end"] + timedelta(minutes=(jitter + 2) % 5))]
        officer = s["officer"]
        if key == ("LOBBY", 1, "22:00"):  # left early and billed honestly: the gap no invoice line shows
            s["end"] = at(2, "05:15")
            clock = [(clock[0][0], s["end"])]
        elif key == ("LOBBY", 2, "06:00"):
            clock = [(s["start"], clock[0][1])]
        elif key == ("LOBBY", 5, "14:00"):
            s["rate"], s["type"] = 57, "OT"
        elif s["post"] == "GATE" and s["day"] < 3 and key[2] == "06:00":
            s["rate"] = 53.5
        elif key == ("GATE", 5, "22:00"):  # the reader outage cuts this officer's night in two
            clock = [(clock[0][0], at(6, "01:00")), (at(6, "04:30"), clock[0][1])]
        elif key == ("DOCK", 1, "06:00"):
            clock = [(at(1, "06:52"), clock[0][1])]
        elif key == ("DOCK", 2, "14:00"):
            clock = [(at(2, "14:06"), clock[0][1])]
        elif key == ("DOCK", 3, "14:00"):
            s["amount"] = 328
        elif key == ("DOCK", 4, "06:00"):
            clock = [(clock[0][0], s["end"])]
        elif key == ("DOCK", 4, "14:00"):  # the same officer worked, and was billed for, the lobby
            s["officer"], clock = 102, []
        elif key == ("DESK", 2, "08:00"):
            clock = [(clock[0][0], None)]
        source = {"GATE": "gate reader", "PARK": "tour scan"}.get(s["post"], "badge reader")
        records += [[officer, s["post"], t(a), t(b) if b else "", source] for a, b in clock]
    invoice = []
    for n, s in enumerate(rows, start=1):
        h = (s["end"] - s["start"]).total_seconds() / 3600
        amount = s["amount"] or h * s["rate"]
        invoice.append([n, s["officer"], s["post"], t(s["start"]), t(s["end"]), f"{h:g}", s["type"], f"{s['rate']:.2f}",
                        f"{amount:.2f}"])
    cards = []
    for o in sorted({s["officer"] for s in rows} | {122}):
        until = "2026-12-09" if o == 131 else f"2027-{o % 12 + 1:02d}-15"
        cards.append([o, GC, f"{int(until[:4]) - 2}{until[4:]}", until, f"GC file {o}"])
        if o // 100 == 2:
            cards.append([o, FP, "2025-09-01", "2027-09-01", f"FP file {o}"])
        if o in (141, 151, 152, 153):
            cards.append([o, FA, "2025-06-01", "2027-06-01", ""])
    posts = [
        ["LOBBY", "Main lobby", "West campus", "yes", 1, "daily", "00:00", "24:00", "38.00", GC],
        ["GATE", "Vehicle gate, armed", "Harbor lab", "yes", 1, "daily", "00:00", "24:00", "52.00", f"{GC} {FP}"],
        ["DOCK", "Loading dock", "West campus", "no", 1, "Mon-Fri", "06:00", "22:00", "36.00", GC],
        ["PARK", "Parking patrol", "West campus", "no", 1, "daily", "22:00", "06:00", "36.00", GC],
        ["DESK", "Reception desk", "Downtown tower", "no", 1, "Mon-Fri", "08:00", "16:00", "37.00", f"{GC} {FA}"],
    ]
    return {
        "tables": {
            "posts": text("posts", posts),
            "credentials": text("credentials", cards),
            "records": text("records", records),
            "approvals": text("approvals", [["EVENT-7 town hall", "DESK", "2026-12-10 17:00", "2026-12-10 22:00", 2, "yes"]]),
            "outages": text("outages", [["Harbor lab", "2026-12-13 01:00", "2026-12-13 04:30", "gate reader ticket 4417"]]),
            "invoice": text("invoice", invoice),
        },
        "terms": {"invoice_number": "GF-1207", "invoice_total": "22528.00", "period_start": "2026-12-07 06:00",
                  "period_days": 7, "received": "2026-12-14", "decide_days": 10, "grace": 7, "overtime": 1.5,
                  "holiday": 1.5, "holidays": "2026-12-25", "credit_hour": 150, "credit_cap": 10, "fill_target": 98,
                  "cure_minutes": 60, "budget": "22250.00"},
        "rulings": [],
    }
