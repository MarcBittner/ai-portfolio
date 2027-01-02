"""Writes the two made-up platforms as a month of hourly database snapshots, plus the right answers.

The answers file is written from the true hourly use, before usage.py reads anything back.
"""

import csv
import json
import math
import random
from datetime import UTC, datetime, timedelta
from pathlib import Path

HOURS = 744  # December 2026
START = datetime(2026, 12, 1, tzinfo=UTC)
EASTERN = -5
NOBODY = "nightly_job"
RESET_AFTER = 400  # counters are set to zero just after this snapshot
MISSING = 269  # this snapshot was never taken

# name, hours behind UTC, busiest hour (Eastern), width in hours, quiet processors, extra at the peak,
# data stored GB, data in daily use GiB, billion reads, billion writes, hour of the nightly reads
MAIN = [
    ("Northfield", -5, 20, 4.5, 2.6, 6.6, 2100, 62, 3.0, 0.50, None),
    ("Lakeside", -5, 9, 2.5, 1.0, 8.0, 1300, 70, 19.5, 0.30, 2),
    ("Redstone", -5, 9, 2.5, 0.5, 3.06, 620, 18, 1.1, 0.15, None),
    ("Bluewater", -6, 10, 2.5, 0.45, 2.95, 520, 17, 1.0, 0.14, None),
    ("Pinecrest", -5, 9, 3.0, 0.45, 2.68, 480, 16, 0.9, 0.12, None),
    ("Greyfield", -6, 10, 2.5, 0.4, 2.74, 430, 15, 0.9, 0.11, None),
    ("Foxglove", -7, 11, 2.5, 0.35, 2.36, 380, 13, 0.7, 0.10, None),
    ("Amberly", -8, 12, 2.5, 0.35, 2.36, 340, 12, 0.7, 0.09, None),
]
EVEN = [
    (name, zone, 9 + (i % 2), 3.0, 0.25, 0.80 + 0.03 * i, 260 + 20 * i, 8 + i % 3, 0.30, 0.06, None)
    for i, (name, zone) in enumerate(
        [("Alderbrook", -5), ("Birchmont", -5), ("Cinderfall", -5), ("Dunmoor", -6),
         ("Elmhollow", -5), ("Fernwick", -6), ("Gorsedale", -5), ("Harrowgate Vale", -5)]
    )
]
SHARED_DATA_GB = 720
NOBODY_MEMORY_GIB = 4
NOBODY_PART = 0.06


def _bump(hour, peak, width):
    distance = min((hour - peak) % 24, (peak - hour) % 24)
    return math.exp(-((distance / width) ** 2) * 2)


def slug(name):
    return name.lower().replace(" ", "-")


def true_use(profiles, seed):
    """{user: {'cpu': [processors per hour], 'reads': [...], 'writes': [...]}}"""
    rng = random.Random(seed)
    use = {}
    for name, _zone, peak, width, quiet, extra, _s, _m, reads, writes, night in profiles:
        cpu, shape_r, shape_w = [], [], []
        for h in range(HOURS):
            when = START + timedelta(hours=h + EASTERN)
            hour = when.hour
            day = 1.0 if when.weekday() < 5 else 0.82
            value = (quiet + extra * _bump(hour, peak, width) * day) * rng.uniform(0.96, 1.04)
            batch = _bump(hour, night, 1.5) if night is not None else 0.0
            cpu.append(value + 2.2 * batch)
            shape_r.append(value * 0.15 + 12 * batch if night is not None else value)
            shape_w.append(value)
        use[slug(name)] = {
            "cpu": cpu,
            "reads": [reads * 1e9 * v / sum(shape_r) for v in shape_r],
            "writes": [writes * 1e9 * v / sum(shape_w) for v in shape_w],
        }
    part = NOBODY_PART / (1 - NOBODY_PART)
    totals = {k: sum(sum(u[k]) for u in use.values()) * part for k in ("cpu", "reads", "writes")}
    night = [_bump((START + timedelta(hours=h + EASTERN)).hour, 2, 2.0) for h in range(HOURS)]
    use[NOBODY] = {k: [totals[k] * v / sum(night) for v in night] for k in totals}
    return use


def write_platform(folder, profiles, seed):
    folder.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed + 1)
    use = true_use(profiles, seed)
    clients = [
        {"slug": slug(p[0]), "name": p[0], "hours_from_utc": p[1], "stored_gb": p[6], "memory_gib": p[7]}
        for p in profiles
    ]
    (folder / "clients.json").write_text(json.dumps(
        {"clients": clients, "shared_data_gb": SHARED_DATA_GB, "nobody_memory_gib": NOBODY_MEMORY_GIB,
         "nobody_user": NOBODY}, indent=1) + "\n")

    server, truth = [], {user: {"cpu": [], "reads": [], "wal": []} for user in use}
    # Statement time includes waiting, so it is a multiple of processor time that changes by the hour.
    waiting = [rng.uniform(1.6, 2.6) for _ in range(HOURS)]
    counters = {user: [0, 0.0, 0, 0] for user in use}
    reset_at = START
    rows = []

    def snap(index):
        when = START + timedelta(hours=index)
        for user, (calls, ms, blocks, wal) in counters.items():
            rows.append([when.strftime("%Y-%m-%dT%H:%M:%SZ"), user, calls, f"{ms:.1f}", blocks, wal,
                         reset_at.strftime("%Y-%m-%dT%H:%M:%SZ")])

    snap(0)
    for h in range(HOURS):
        for user, series in use.items():
            ms = round(series["cpu"][h] * 3_600_000 * waiting[h], 1)
            blocks = round(series["reads"][h])
            wal = round(series["writes"][h]) * 4096
            counters[user][0] += round(series["cpu"][h] * 90_000)
            counters[user][1] += ms
            counters[user][2] += blocks
            counters[user][3] += wal
            truth[user]["cpu"].append(series["cpu"][h])
            truth[user]["reads"].append(blocks)
            truth[user]["wal"].append(wal)
        server.append(sum(series["cpu"][h] for series in use.values()))
        if h + 1 != MISSING:
            snap(h + 1)
        if h + 1 == RESET_AFTER:
            counters = {user: [0, 0.0, 0, 0] for user in use}
            reset_at = START + timedelta(hours=h + 1)

    with (folder / "snapshots.csv").open("w", newline="") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow(["snapshot_utc", "usename", "calls", "total_exec_time", "shared_blks_read",
                      "wal_bytes", "stats_reset"])
        out.writerows(rows)
    with (folder / "server.csv").open("w", newline="") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow(["hour_start_utc", "busy_processors"])
        for h, value in enumerate(server):
            out.writerow([(START + timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M:%SZ"), f"{value:.6f}"])
    return truth


def answers(truth):
    """The right hourly use per user: the missing hour and the next share their sum equally."""
    out = {"missing_hours": [MISSING - 1, MISSING], "reset_after_hour": RESET_AFTER, "users": {}}
    for user, series in truth.items():
        row = {}
        for key, values in series.items():
            values = list(values)
            if key != "cpu":
                pair = (values[MISSING - 1] + values[MISSING]) / 2
                values[MISSING - 1] = values[MISSING] = pair
            row[key + "_total"] = round(sum(values), 3)
            row[key + "_samples"] = [round(values[h], 3) for h in (0, MISSING - 1, MISSING, RESET_AFTER, HOURS - 1)]
        out["users"][user] = row
    return out


def main():
    data = Path(__file__).parent / "data"
    (data / "answers.json").write_text(json.dumps(answers(write_platform(data / "main", MAIN, 11)), indent=1) + "\n")
    write_platform(data / "even", EVEN, 23)


if __name__ == "__main__":
    main()
