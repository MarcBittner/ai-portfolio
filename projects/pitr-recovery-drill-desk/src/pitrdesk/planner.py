"""Deterministic restore planner: picks the base backup, proves the WAL chain, and prices
the restore. Nothing here calls a model."""

from __future__ import annotations

from pitrdesk.catalog import RETENTION_DAYS, Catalog, iso

RESTORE_MB_S_PER_JOB = 150
REPLAY_SPEEDUP = 12
VERIFY_MIN = 10


def restore_minutes(size_gb: float, jobs: int) -> float:
    return size_gb * 1024 / (RESTORE_MB_S_PER_JOB * jobs) / 60


def replay_minutes(span_s: float) -> float:
    return span_s / 60 / REPLAY_SPEEDUP


def _until_for(cat: Catalog, backup: dict) -> int:
    """Latest instant <= target reachable from this backup through an unbroken WAL chain."""
    need_last = cat.seg_for(cat.target)
    for seq in range(backup["start_seq"], need_last + 1):
        if seq > cat.last_seq or seq in cat.missing:
            return cat.seg_time(seq)
    return cat.target


def plan(cat: Catalog, rto_min: int) -> dict:
    findings: list[dict] = []
    oldest = min(b["start"] for b in cat.backups)
    usable = [b for b in cat.backups if b["status"] == "ok" and b["end"] <= cat.target]
    for b in cat.backups:
        if b["status"] != "ok":
            findings.append({"level": "warn", "text": f"base backup {b['id']} is marked "
                             f"{b['status']}; it cannot be used and the previous one carries "
                             "the replay"})
    if not usable:
        findings.append({"level": "error", "text": f"no usable base backup before "
                         f"{iso(cat.target)}: the oldest retained backup starts "
                         f"{iso(oldest)} (retention {RETENTION_DAYS} days)"})
        return _result(cat, "impossible", None, None, findings, rto_min)
    best, best_until = None, -1
    for b in sorted(usable, key=lambda x: x["end"]):
        u = _until_for(cat, b)
        if u >= best_until:
            best, best_until = b, u
    verdict = "full" if best_until >= cat.target else "partial"
    first_bad = next((s for s in range(best["start_seq"], cat.seg_for(cat.target) + 1)
                      if s > cat.last_seq or s in cat.missing), None)
    if first_bad is not None:
        if first_bad in cat.missing:
            n = len(cat.missing)
            findings.append({"level": "error", "text": f"WAL segment {first_bad} "
                             f"({iso(cat.seg_time(first_bad))}) is missing from the archive "
                             f"({n} segments in the gap); replay must stop before it"})
        else:
            findings.append({"level": "error", "text": "the archive ends at "
                             f"{iso(cat.seg_time(cat.last_seq + 1))}; later WAL never arrived "
                             "(check pg_stat_archiver failed_count and archive_command)"})
        lost = cat.target - best_until
        findings.append({"level": "error", "text": f"recoverable until {iso(best_until)}: "
                         f"{lost // 60} minutes of committed data before the incident cannot "
                         "be replayed"})
    return _result(cat, verdict, best, best_until, findings, rto_min)


def _result(cat, verdict, backup, until, findings, rto_min) -> dict:
    out = {"verdict": verdict, "target": cat.target, "target_iso": iso(cat.target),
           "backup": backup["id"] if backup else None, "until": until,
           "until_iso": iso(until) if until is not None else None,
           "loss_s": (cat.target - until) if until is not None else None,
           "findings": findings, "restore_min": None, "replay_min": None, "total_min": None,
           "rto_min": rto_min, "rto_ok": None, "commands": []}
    if backup is None:
        return out
    rest = restore_minutes(backup["size_gb"], cat.jobs)
    rep = replay_minutes(until - backup["start"])
    total = rest + rep + VERIFY_MIN
    out.update(restore_min=round(rest, 1), replay_min=round(rep, 1), total_min=round(total, 1),
               rto_ok=total <= rto_min)
    if not out["rto_ok"]:
        findings.append({"level": "warn", "text": f"estimated {total:.0f} min exceeds the "
                         f"{rto_min} min recovery time objective ({rest:.0f} restore + "
                         f"{rep:.0f} replay + {VERIFY_MIN} verify)"})
    out["commands"] = commands(backup["id"], until, cat.jobs)
    return out


def commands(backup_id: str, until: int, jobs: int) -> list[str]:
    target = iso(until)
    return [
        "systemctl stop postgresql-16",
        "mv /var/lib/pgsql/16/data /var/lib/pgsql/16/data.pre-restore",
        f'pgbackrest --stanza=main --set={backup_id} --type=time "--target={target}" '
        f"--target-action=promote --process-max={jobs} restore",
        "systemctl start postgresql-16",
        "psql -Atc \"select pg_is_in_recovery(), now() - pg_postmaster_start_time()\"",
        "psql -Atc \"select max(created_at) from billing.invoice_line\"  # data-level check",
    ]

