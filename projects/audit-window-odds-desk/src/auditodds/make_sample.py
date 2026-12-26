"""Writes the invented exports in src/auditodds/sample. Same seed, same files."""

import csv
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

START, TODAY = datetime(2025, 12, 1), datetime(2026, 11, 16)
OUT = Path(__file__).parent / "sample"
PEOPLE = ["aroha", "bram", "chidi", "dana", "elif", "farid", "greta", "hugo", "ines", "jonas", "kemi", "lars"]
REPOS = ["web-app", "accounts-api", "billing-api", "report-worker", "mobile-gateway", "search-api"]
VENDORS = [
    "Mail delivery",
    "Error tracking",
    "Payroll",
    "Card payments",
    "Support desk",
    "Cloud hosting",
    "Log storage",
    "Sign-on service",
    "Video calls",
    "Code hosting",
    "Product analytics",
    "Background checks",
    "Backup storage",
    "Status page",
    "Penetration tester",
    "Translation agency",
    "Chat tool",
    "Contract signing",
    "Laptop management",
    "Data warehouse",
]
TITLES = [
    "Outdated image library",
    "Missing rate limit on sign-in",
    "Verbose error page",
    "Old TLS setting on a test host",
    "Session not ended on password change",
    "Vulnerable parser version",
    "Open storage listing",
    "Weak file type check",
]


def z(t):
    return t.strftime("%Y-%m-%dT%H:%MZ") if t else ""


def workdays(rng, first, last, n):
    out = []
    while len(out) < n:
        t = first + timedelta(minutes=rng.randrange(int((last - first).total_seconds() // 60)))
        if t.weekday() < 5 and 8 <= t.hour < 18:
            out.append(t)
    return sorted(out)


def changes(rng):
    # In March two repositories moved, and for four weeks nothing asked for a second person.
    moved = (datetime(2026, 3, 2), datetime(2026, 3, 28))
    rows = []
    for n, at in enumerate(workdays(rng, START, TODAY, 1180), 1):
        repo = rng.choices(REPOS, [30, 20, 14, 12, 10, 14])[0]
        author = rng.choice(PEOPLE)
        other = rng.choice([p for p in PEOPLE if p != author])
        approver, approved, emergency = other, at - timedelta(minutes=rng.randint(20, 900)), "no"
        if repo in ("billing-api", "accounts-api") and moved[0] <= at < moved[1]:
            approver, approved = (author, at - timedelta(minutes=5)) if rng.random() < 0.7 else ("", None)
        elif rng.random() < 0.02:
            emergency, approved = "yes", at + timedelta(hours=rng.randint(1, 20))
        scan, scanned = "pass", at - timedelta(minutes=rng.randint(8, 60))
        # From August the gateway has its own pipeline, which leaves the scan out now and then.
        if repo == "mobile-gateway" and at >= datetime(2026, 8, 24) and rng.random() < 0.42:
            scan, scanned = "skipped", None
        rows.append([f"CH-{n:04d}", repo, author, approver, z(approved), z(at), scan, z(scanned), emergency])
    return rows


def leavers(rng):
    rows = []
    for n, at in enumerate(workdays(rng, START, TODAY - timedelta(days=5), 38), 1):
        contractor = n % 3 == 0
        late = contractor and n in (12, 33)
        gone = at + (timedelta(days=rng.randint(4, 19)) if late else timedelta(hours=rng.randint(1, 20)))
        rows.append([f"LV-{n:02d}", f"{'Contractor' if contractor else 'Employee'} {n:02d}", z(at), z(gone)])
    return rows


def findings(rng):
    rows = []
    for n, at in enumerate(workdays(rng, START - timedelta(days=20), TODAY, 170), 1):
        severity = rng.choices(["critical", "high", "medium"], [12, 58, 30])[0]
        limit = {"critical": 7, "high": 30, "medium": 90}[severity]
        fixed, accepted = at + timedelta(days=rng.randint(1, limit - 1)), None
        if severity != "medium" and rng.random() < (0.004 if at < datetime(2026, 8, 15) else 0.10):
            fixed = at + timedelta(days=limit + rng.randint(2, 20))
            if rng.random() < 0.3:
                fixed, accepted = None, at + timedelta(days=limit + 3)
        elif rng.random() < 0.04:
            fixed, accepted = None, at + timedelta(days=limit - 1)
        fixed = fixed if fixed and fixed < TODAY else None
        rows.append([f"FN-{n:03d}", rng.choice(TITLES), severity, z(at), z(fixed), z(accepted)])
    return rows


def vendors(rng):
    rows = []
    for n, name in enumerate(VENDORS, 1):
        due = datetime(2026, 1, 5) + timedelta(days=n * 18)
        done = due - timedelta(days=rng.randint(1, 25))
        if n == 11:
            done = due + timedelta(days=9)
        rows.append([f"VN-{n:02d}", name, due.strftime("%Y-%m-%d"), done.strftime("%Y-%m-%d") if done < TODAY else ""])
    return rows


CONTRACTS = [
    ["Harbour insurer", 640000, "2027-04-30", "no", "yes"],
    ["Regional bank", 1200000, "2027-05-31", "yes", "yes"],
    ["Clinic network", 480000, "2027-03-31", "no", "yes"],
    ["School district", 150000, "2027-06-30", "no", "no"],
    ["Freight group", 320000, "2027-04-15", "no", "yes"],
]


def write(out: Path):
    rng = random.Random(77)
    from auditodds.records import FILES

    for key, rows in {
        "changes": changes(rng),
        "leavers": leavers(rng),
        "findings": findings(rng),
        "vendors": vendors(rng),
        "contracts": CONTRACTS,
    }.items():
        with open(out / f"{key}.csv", "w", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(FILES[key])
            w.writerows(rows)


if __name__ == "__main__":
    write(Path(sys.argv[1]) if len(sys.argv) > 1 else OUT)
