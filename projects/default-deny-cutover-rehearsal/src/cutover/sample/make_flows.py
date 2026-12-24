"""Writes flows.csv: three invented weeks of connection counts, the same on each run."""
import datetime as dt
import random
from pathlib import Path

START, DAYS = dt.date(2026, 12, 1), 21
COORD, NURSE, SUPER = r"CORP\care-coordinators", r"CORP\nurse-clinicians", r"CORP\call-supervisors"
DAILY, WORK, FRIDAY = range(7), range(5), (4,)
# ingress, sources, destination, protocol, port, login group, about how many a day, weekdays
KINDS = [
    ("fw-campus/staff", ["10.20.1.14", "10.20.4.88", "10.20.9.31"], "10.30.10.10", "tcp", 443, COORD, 900, DAILY),
    ("fw-campus/staff", ["10.20.2.40"], "10.30.10.10", "tcp", 443, NURSE, 310, DAILY),
    ("fw-colo/remote", ["10.21.3.7", "10.21.30.19"], "10.30.10.10", "tcp", 443, COORD, 1400, DAILY),
    ("fw-colo/remote", ["10.21.8.44"], "10.30.10.10", "tcp", 443, NURSE, 420, DAILY),
    ("fw-campus/voice", ["10.20.32.71", "10.20.33.18"], "10.30.10.20", "tcp", 5061, "", 260, DAILY),
    ("fw-campus/voice", ["10.20.32.71", "10.20.33.18"], "10.30.10.20", "udp", 17204, "", 240, DAILY),
    ("fw-colo/remote", ["10.21.3.7"], "10.30.10.20", "tcp", 5061, COORD, 520, DAILY),
    ("fw-colo/remote", ["10.21.3.7"], "10.30.10.20", "udp", 20118, COORD, 510, DAILY),
    ("fw-campus/staff", ["10.20.2.40"], "10.50.12.20", "tcp", 443, NURSE, 180, WORK),
    ("fw-colo/remote", ["10.21.8.44"], "10.50.12.20", "tcp", 443, NURSE, 260, DAILY),
    ("fw-campus/staff", ["10.20.11.5"], "10.40.8.15", "tcp", 443, SUPER, 60, WORK),
    ("fw-campus/staff", ["10.20.1.14"], "10.30.10.53", "udp", 53, COORD, 5200, DAILY),
    ("fw-colo/remote", ["10.21.3.7"], "10.30.10.53", "udp", 53, COORD, 7100, DAILY),
    ("fw-campus/voice", ["10.20.32.71"], "10.30.10.53", "udp", 53, "", 300, DAILY),
    ("fw-campus/building", ["10.20.48.30"], "10.30.10.53", "udp", 53, "", 280, DAILY),
    ("fw-campus/building", ["10.20.49.12"], "10.30.10.62", "tcp", 554, "", 48, DAILY),
    ("fw-campus/building", ["10.20.48.30"], "10.30.10.61", "tcp", 443, "", 610, DAILY),
    ("fw-acquired/office", ["10.40.17.22"], "10.30.10.10", "tcp", 443, r"ACQ\care-team", 350, WORK),
    ("fw-acquired/office", ["10.40.17.22"], "10.30.10.53", "udp", 53, r"ACQ\care-team", 1900, WORK),
    ("fw-acquired/servers", ["10.40.200.12"], "10.30.90.10", "tcp", 22, "", 4, DAILY),
    ("fw-colo/apps", ["10.30.10.10"], "10.30.20.15", "tcp", 1433, "", 8800, DAILY),
    ("aws", ["10.50.12.20"], "10.30.20.15", "tcp", 1433, "", 2100, DAILY),
    ("fw-colo/apps", ["10.30.10.60"], "10.20.51.200", "tcp", 9100, "", 90, WORK),
    ("fw-colo/apps", ["10.30.10.53"], "10.40.4.10", "tcp", 135, "", 96, DAILY),
    ("fw-colo/apps", ["10.30.10.53"], "10.40.4.10", "tcp", 389, "", 140, DAILY),
    ("fw-colo/apps", ["10.30.10.53"], "10.40.4.10", "tcp", 49668, "", 96, DAILY),
    ("fw-colo/data", ["10.30.20.15"], "10.50.30.5", "tcp", 443, "", 12, DAILY),
    ("fw-colo/partners", ["172.20.5.10"], "10.30.90.10", "tcp", 22, "", 9, WORK),
    ("fw-colo/exchange", ["10.30.90.10"], "172.20.5.10", "tcp", 22, "", 2, FRIDAY),
    # In no service of the plan: a desktop that reads the database, and an old file share.
    ("fw-campus/staff", ["10.20.3.77"], "10.30.20.15", "tcp", 1433, r"CORP\finance-ops", 6, WORK),
    ("fw-acquired/servers", ["10.40.200.30"], "10.30.10.60", "tcp", 445, "", 15, DAILY),
]


def lines() -> str:
    rnd = random.Random(7)
    out = ["day,ingress,src,dst,proto,dport,user_group,sessions"]
    for n in range(DAYS):
        day = START + dt.timedelta(n)
        for at, sources, dst, proto, port, group, about, when in KINDS:
            if day.weekday() in when:
                quiet = 0.3 if day.weekday() > 4 else 1
                out += [f"{day},{at},{s},{dst},{proto},{port},{group},{max(1, round(about * quiet * rnd.uniform(.8, 1.2)))}" for s in sources]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    Path(__file__).with_name("flows.csv").write_text(lines())
