"""Writes src/slareview/sample. Ordinary tickets come from a fixed seed; the disputed ones are written out by hand."""
import csv
import json
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "src"))
from slareview.contract import Contract

OUT = ROOT / "src/slareview/sample"
TERMS = {
    "contract": {
        "provider": "Sample managed IT provider", "timezone": "America/New_York", "support_days": [0, 1, 2, 3, 4],
        "support_start": "08:00", "support_end": "18:00", "holidays": ["2026-11-26", "2026-11-27", "2026-12-25"],
        "targets": {
            "P1": {"response": 15, "resolution": 240, "around_the_clock": True},
            "P2": {"response": 60, "resolution": 480, "around_the_clock": False},
            "P3": {"response": 240, "resolution": 1200, "around_the_clock": False},
            "P4": {"response": 480, "resolution": 3000, "around_the_clock": False}},
        "sla_target": 95,
        "credit_tiers": [{"below": 95, "credit": 5}, {"below": 90, "credit": 10}, {"below": 85, "credit": 15}],
        "question_grace": 30, "reopen_days": 7,
        "rates": {"user": 95, "device": 14, "hour": 165, "fixed": {"Network monitoring": 850, "Microsoft 365 backup": 420}},
        "work_orders": {"WO-2611": 8}, "dispute_days": 15, "misses_for_exit": 3, "window_months": 6,
        "history": [{"month": "2026-06", "rate": 96.4}, {"month": "2026-07", "rate": 97.1},
                    {"month": "2026-08", "rate": 93.8}, {"month": "2026-09", "rate": 95.6},
                    {"month": "2026-10", "rate": 94.2}],
        "renewal_date": "2027-03-31", "notice_days": 90, "exit_fee_percent": 50, "renewal_months": 12},
    "review": {"period": "2026-11", "today": "2026-12-07", "invoice_number": "INV-20611", "invoice_date": "2026-12-01"}}

# opened, priority, requester, summary, reported response, reported resolution, events
HAND = [
    ("11-10 09:05", "P2", "board.02", "Board pack will not open on a board member's iPad", "met", "met", [
        ("11-10 09:20", "tech", "message"), ("11-10 11:00", "tech", "status", "Waiting on user"),
        ("11-11 14:00", "tech", "status", "In progress"), ("11-11 15:30", "tech", "status", "Resolved")]),
    ("11-03 13:00", "P2", "finance.04", "Conditional Access pilot blocks the payroll app", "met", "met", [
        ("11-03 13:12", "tech", "message"), ("11-03 15:30", "tech", "status", "Waiting on user"),
        ("11-05 09:00", "tech", "status", "In progress"), ("11-05 10:10", "tech", "status", "Resolved")]),
    ("11-16 08:30", "P3", "sales.11", "Outlook keeps asking for a password", "met", "met", [
        ("11-16 09:40", "tech", "message"), ("11-16 14:00", "tech", "status", "Waiting on user"),
        ("11-19 09:00", "tech", "status", "In progress"), ("11-19 11:00", "tech", "status", "Resolved")]),
    ("11-18 10:00", "P2", "legal.01", "Shared drive missing after the laptop swap", "met", "met", [
        ("11-18 10:25", "tech", "message"), ("11-18 13:00", "tech", "status", "Waiting on user"),
        ("11-18 17:30", "tech", "status", "In progress"), ("11-19 08:40", "tech", "status", "Resolved")]),
    ("11-05 08:15", "P2", "sales.03", "Okta sign-in loop after the Entra ID move", "met", "met", [
        ("11-05 08:30", "tech", "message"), ("11-05 10:00", "tech", "message", "Asked for a screenshot"),
        ("11-05 10:00", "tech", "status", "Waiting on user"), ("11-05 10:45", "user", "message"),
        ("11-06 13:00", "tech", "status", "In progress"), ("11-06 14:15", "tech", "status", "Resolved")]),
    ("11-12 09:30", "P3", "people.02", "New hire's laptop is not enrolled in Intune", "met", "met", [
        ("11-12 10:15", "tech", "message"), ("11-12 15:00", "tech", "message", "Asked for the serial number"),
        ("11-12 15:00", "tech", "status", "Waiting on user"), ("11-12 15:20", "user", "message"),
        ("11-17 11:00", "tech", "status", "In progress"), ("11-17 12:30", "tech", "status", "Resolved")]),
    ("11-09 11:00", "P2", "office.01", "Boardroom display has no signal", "met", "met", [
        ("11-09 11:20", "tech", "message"), ("11-09 13:00", "tech", "status", "Waiting on vendor"),
        ("11-12 10:00", "tech", "status", "In progress"), ("11-12 11:00", "tech", "status", "Resolved")]),
    ("11-13 08:20", "P3", "design.05", "Mac stuck on an old macOS, Jamf update policy fails", "met", "met", [
        ("11-13 09:00", "tech", "message"), ("11-13 16:00", "tech", "status", "On hold"),
        ("11-18 09:00", "tech", "status", "In progress"), ("11-18 13:00", "tech", "status", "Resolved")]),
    ("11-04 08:10", "P2", "finance.01", "Finance lead locked out during month end", "met", "met", [
        ("11-04 08:30", "tech", "message"), ("11-04 11:15", "tech", "priority", "P3"),
        ("11-05 11:40", "tech", "status", "Resolved")]),
    ("11-17 09:00", "P2", "ops.07", "Meraki access point offline on the third floor", "met", "met", [
        ("11-17 09:15", "tech", "message"), ("11-17 12:00", "tech", "status", "Resolved"),
        ("11-18 09:10", "user", "status", "In progress"), ("11-18 16:40", "tech", "status", "Resolved")]),
    ("11-19 14:00", "P2", "sales.08", "VPN drops every ten minutes", "met", "", [("11-19 14:30", "tech", "message")]),
    ("11-20 10:30", "P3", "people.05", "Leaver's laptop not wiped", "met", "", [
        ("11-20 11:10", "tech", "message"), ("12-02 15:00", "tech", "status", "Resolved")]),
    ("11-11 13:30", "P3", "design.02", "Teams room camera freezes in calls", "excluded", "excluded", [
        ("11-11 14:20", "tech", "message"), ("11-17 10:00", "tech", "status", "Closed as duplicate", "4099")]),
    ("11-06 09:00", "P2", "ops.03", "Badge printer offline", "met", "met", [
        ("11-06 09:01", "system", "message"), ("11-06 11:35", "tech", "message"),
        ("11-06 13:00", "tech", "status", "Resolved")]),
    ("11-23 08:45", "P2", "finance.06", "Phishing mail reported by a user", "met", "met", [
        ("11-23 08:46", "system", "message"), ("11-23 10:50", "tech", "message"),
        ("11-23 12:30", "tech", "status", "Resolved")]),
    ("11-25 13:00", "P2", "legal.03", "Scanner to email stopped", "met", "missed", [
        ("11-25 13:20", "tech", "message"), ("11-30 09:30", "tech", "status", "Resolved")]),
    ("10-29 08:30", "P2", "sales.14", "CRM plug-in missing in Outlook", "met", "met", [
        ("10-29 08:50", "tech", "message"), ("11-02 10:00", "tech", "status", "Resolved")]),
]
ORDINARY = [
    ("P2", "Cannot reach the file share"), ("P2", "Teams call quality is poor"), ("P2", "Laptop will not start"),
    ("P2", "Locked out after a phone change"), ("P3", "Install a PDF editor"), ("P3", "Printer queue is stuck"),
    ("P3", "Second monitor is not detected"), ("P3", "Mailbox is full"), ("P3", "BitLocker asks for a recovery key"),
    ("P3", "Company Portal app will not install"), ("P3", "Jamf Self Service is empty"), ("P3", "Docking station fails"),
    ("P3", "Access to a shared mailbox"), ("P4", "Set up a new starter"), ("P4", "Order a headset"),
    ("P4", "Change a mailing list"), ("P4", "Move a phone number"), ("P4", "Laptop refresh booking")]
DEPARTMENTS = {"sales": 46, "ops": 34, "finance": 18, "design": 16, "people": 10, "legal": 8, "office": 6, "board": 7}


def main():
    rng = random.Random(611)
    cal = Contract(**TERMS["contract"]).calendar()
    rows = []
    for opened, priority, who, summary, response, resolution, events in HAND:
        rows.append((f"2026-{opened}", priority, who, summary, response, resolution,
                     [(f"2026-{e[0]}", *e[1:]) for e in events]))

    def text(at):
        return f"{at.astimezone(cal.tz):%Y-%m-%d %H:%M}"

    def ordinary(late=False, priority=None):
        kind, summary = rng.choice([o for o in ORDINARY if priority in (None, o[0])])
        target = TERMS["contract"]["targets"][kind]
        last = {"P2": 23, "P3": 19, "P4": 13}[kind]
        opened = datetime(2026, 11, rng.randint(2, last), rng.randint(8, 16), rng.randint(0, 59), tzinfo=cal.tz)
        while not cal.minutes(opened, opened + timedelta(minutes=5)):
            opened += timedelta(days=1)
        reply = cal.advance(opened, rng.randint(3, int(target["response"] * .8)))
        work = int(target["resolution"] * (rng.uniform(1.1, 1.6) if late else rng.uniform(.15, .8)))
        work = max(work, cal.minutes(opened, reply) + 20)
        events = [(text(opened + timedelta(minutes=1)), "system", "message"), (text(reply), "tech", "message")]
        pause = rng.random()
        at = reply
        if pause < .3 and not late:
            at = cal.advance(reply, 5)
            back = cal.advance(at, rng.randint(30, 700))
            if pause < .22:
                events += [(text(at), "tech", "message", "Question to the user"),
                           (text(at), "tech", "status", "Waiting on user"), (text(back), "user", "message"),
                           (text(back + timedelta(minutes=4)), "tech", "status", "In progress")]
            else:
                events += [(text(at), "tech", "status", "Waiting on vendor", f"CASE-{rng.randint(20000, 99999)}"),
                           (text(back), "tech", "status", "In progress")]
            at = back + timedelta(minutes=4)
        done = cal.advance(at, max(10, work - cal.minutes(opened, reply)))
        events.append((text(done), "tech", "status", "Resolved"))
        who = rng.choice([d for d, n in DEPARTMENTS.items() for _ in range(n) if d != "board"])
        rows.append((text(opened), kind, f"{who}.{rng.randint(1, DEPARTMENTS[who]):02d}", summary, "met",
                     "missed" if late else "met", events))

    for _ in range(126):
        ordinary()
    ordinary(late=True, priority="P2")
    ordinary(late=True, priority="P3")

    rows.sort(key=lambda r: r[0])
    tickets, events = [], []
    for number, (opened, priority, who, summary, response, resolution, history) in enumerate(rows, 4101):
        tickets.append([number, opened, priority, f"{who}@example.com", summary, response, resolution])
        events += [[number, *e, *[""] * (5 - len(e))] for e in history]
    save("tickets", "ticket,opened,priority,requester,summary,reported_response,reported_resolution", tickets)
    save("events", "ticket,at,by,event,value,ref", events)

    people = [[f"{d}.{n:02d}@example.com", "person", ""] for d, count in DEPARTMENTS.items() for n in range(1, count + 1)]
    left = {"sales.17": "2026-08-14", "sales.29": "2026-09-30", "ops.12": "2026-10-09", "ops.21": "2026-07-31",
            "finance.11": "2026-10-23", "design.09": "2026-11-13"}
    for p in people:
        p[2] = left.get(p[0].split("@")[0], "")
    people += [[f"{m}@example.com", "shared", ""] for m in ("info", "invoices", "careers")]
    people += [["scan-to-mail@example.com", "service", ""]]
    owners = [p[0] for p in people if p[1] == "person"]
    devices = [[f"{'MAC' if i % 3 == 0 else 'WIN'}-{i:04d}", "Jamf" if i % 3 == 0 else "Intune", o, ""]
               for i, o in enumerate(owners, 1)]
    for i, day in ((14, "2026-09-18"), (38, "2026-08-28"), (57, "2026-10-16"), (71, "2026-10-16"), (102, "2026-11-20")):
        devices[i][3] = day
    save("people", "email,kind,last_day", people)
    save("devices", "serial,managed_by,owner,retired_on", devices)

    unbilled = {"people.09@example.com", "WIN-0140", "MAC-0141", "WIN-0142"}
    bill = [["user", p[0], 1, 95, ""] for p in people if p[0] not in unbilled and p[0] != "scan-to-mail@example.com"]
    bill += [["user", "ops.30@example.com", 1, 95, ""]]
    bill += [["device", d[0], 1, 14, ""] for d in devices if d[0] not in unbilled]
    bill += [["fixed", "Network monitoring", 1, 910, ""], ["fixed", "Microsoft 365 backup", 1, 420, ""],
             ["hours", "Meeting room refit", 10, 165, "WO-2611"], ["hours", "After-hours support for a director", 3, 165, ""]]
    save("invoice", "line,kind,item,quantity,unit_price,ref", [[i, *b] for i, b in enumerate(bill, 1)])
    (OUT / "contract.json").write_text(json.dumps(TERMS, indent=1) + "\n")


def save(name, head, rows):
    with open(OUT / f"{name}.csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(head.split(","))
        w.writerows(rows)


main()
