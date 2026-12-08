"""Synthetic backup and WAL-archive catalogs. Each scenario carries its own ground truth
(`truth`), built from how the catalog was damaged, never from the planner."""

from __future__ import annotations

import random
from dataclasses import dataclass, field

SEG_S = 300
RETENTION_DAYS = 7
DAY = 86400
NOW = 1_773_331_200  # 2026-03-12 16:00:00 UTC


def label(ts: int) -> str:
    t = ts % DAY
    day = (ts - t) // DAY
    y, m, d = _ymd(day)
    return f"{y:04d}{m:02d}{d:02d}-{t // 3600:02d}{t % 3600 // 60:02d}{t % 60:02d}F"


def _ymd(days: int) -> tuple[int, int, int]:
    z = days + 719468
    era = z // 146097
    doe = z - era * 146097
    yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
    doy = doe - (365 * yoe + yoe // 4 - yoe // 100)
    mp = (5 * doy + 2) // 153
    d = doy - (153 * mp + 2) // 5 + 1
    m = mp + 3 if mp < 10 else mp - 9
    return yoe + era * 400 + (m <= 2), m, d


def iso(ts: int) -> str:
    t = ts % DAY
    y, m, d = _ymd((ts - t) // DAY)
    return f"{y:04d}-{m:02d}-{d:02d} {t // 3600:02d}:{t % 3600 // 60:02d}:{t % 60:02d}+00"


@dataclass
class Scenario:
    id: str
    title: str
    blurb: str
    guided: int
    db_gb: int
    jobs: int
    rpo_s: int
    rto_min: int
    incident: str


SCENARIOS: dict[str, Scenario] = {s.id: s for s in [
    Scenario("clean", "Bad DELETE, clean archive",
             "A batch job deleted rows at 14:07. Every backup and WAL segment is there.",
             1, 180, 4, 300, 150, "DELETE without WHERE on a billing table"),
    Scenario("wal-gap", "A hole in the WAL archive",
             "Three segments around 13:40 never reached the archive.",
             2, 180, 4, 300, 150, "Bad DELETE; archive_command failed silently for 15 minutes"),
    Scenario("failed-backup", "Last night's backup failed",
             "Today's 02:00 base backup is marked failed, so the plan falls back a day.",
             3, 120, 4, 300, 150, "Schema change dropped a column that is still read"),
    Scenario("retention", "Noticed too late",
             "The bad data was found nine days after it was written; retention is seven.",
             4, 180, 4, 300, 150, "Mis-applied discount found in month-end review"),
    Scenario("big-db", "Large database, slow restore",
             "2.4 TB restored with two jobs: does it fit the recovery time objective?",
             5, 2400, 2, 300, 240, "Region storage fault; recover the primary"),
    Scenario("archiver-stalled", "Archiver stopped at 13:20",
             "No segment has been archived since 13:20; the incident is at 14:07.",
             6, 180, 4, 300, 150, "Bad UPDATE; pg_stat_archiver shows failures since 13:20"),
]}


@dataclass
class Catalog:
    scenario: str
    seed: int
    now: int
    db_gb: int
    jobs: int
    backups: list[dict]
    first_seq: int
    last_seq: int
    missing: list[int]
    target: int
    base: int
    truth: dict = field(default_factory=dict)

    def seg_time(self, seq: int) -> int:
        return self.base + (seq - self.first_seq) * SEG_S

    def seg_for(self, ts: int) -> int:
        return self.first_seq + (ts - self.base) // SEG_S


def build(scenario: str, seed: int = 0) -> Catalog:
    sc = SCENARIOS[scenario]
    rnd = random.Random(f"{scenario}:{seed}")
    now = NOW
    midnight = now - now % DAY
    jitter = rnd.randrange(0, 6) * 60
    size = max(10, int(sc.db_gb * (0.9 + 0.2 * rnd.random())))
    target = midnight + 14 * 3600 + 6 * 60 + 59 + jitter
    oldest_day = midnight - (RETENTION_DAYS - 1) * DAY
    base0 = oldest_day + 2 * 3600
    first_seq = 1000
    last_time = now - now % SEG_S - SEG_S
    backups = []
    t = base0
    while t <= midnight + 2 * 3600:
        seq = first_seq + (t - base0) // SEG_S
        dur = int(size * 1024 / 180)
        backups.append({"id": label(t), "start": t, "end": t + dur, "start_seq": seq,
                        "size_gb": size, "status": "ok"})
        t += DAY
    missing: list[int] = []
    last_seq = first_seq + (last_time - base0) // SEG_S
    if scenario == "wal-gap":
        gap_start = first_seq + (midnight + 13 * 3600 + 35 * 60 + rnd.randrange(0, 3) * 300
                                 - base0) // SEG_S
        missing = [gap_start, gap_start + 1, gap_start + 2]
    elif scenario == "failed-backup":
        backups[-1]["status"] = "failed"
    elif scenario == "retention":
        target = midnight - 9 * DAY + 11 * 3600 + 30 * 60 + jitter
    elif scenario == "archiver-stalled":
        last_seq = first_seq + (midnight + 13 * 3600 + 20 * 60 - base0) // SEG_S - 1
    cat = Catalog(scenario, seed, now, size, sc.jobs, backups, first_seq, last_seq, missing,
                  target, base0)
    cat.truth = _truth(cat)
    return cat


def _truth(cat: Catalog) -> dict:
    """Ground truth from the damage itself, in seconds."""
    sc = cat.scenario
    if sc == "retention":
        return {"verdict": "impossible", "until": None, "backup": None}
    if sc == "wal-gap":
        return {"verdict": "partial", "until": cat.seg_time(cat.missing[0]),
                "backup": cat.backups[-1]["id"]}
    if sc == "archiver-stalled":
        return {"verdict": "partial", "until": cat.seg_time(cat.last_seq + 1),
                "backup": cat.backups[-1]["id"]}
    idx = -2 if sc == "failed-backup" else -1
    return {"verdict": "full", "until": cat.target, "backup": cat.backups[idx]["id"]}
