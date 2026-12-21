import hashlib
import re
import time
from collections import defaultdict
from datetime import date

from django.db import transaction

from . import legacy
from .models import AllocRun, LegacyUsage, Line, Ownership, Quarantine, SyncRun, Usage

RULE_VERSION = "r3"
MIN_PAYOUT_CENTS = 100
ESCROW = "ESCROW"
ISRC_RE = re.compile(r"^[A-Z]{2}[A-Z0-9]{3}\d{7}$")
MONTH_NAMES = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8, "sep": 9, "oct": 10,
               "nov": 11, "dec": 12}


def bootstrap() -> None:
    from django.core.management import call_command

    call_command("migrate", run_syncdb=True, verbosity=0)
    if not LegacyUsage.objects.exists():
        legacy.seed()


def reset() -> None:
    for model in (Line, AllocRun, Usage, Quarantine, SyncRun, LegacyUsage, Ownership):
        model.objects.all().delete()
    legacy.seed()


def parse_period(raw: str) -> date:
    raw = raw.strip()
    if m := re.fullmatch(r"(\d{4})-(\d{2})", raw):
        y, mo = int(m[1]), int(m[2])
    elif m := re.fullmatch(r"(\d{2})/(\d{4})", raw):
        y, mo = int(m[2]), int(m[1])
    elif (m := re.fullmatch(r"([A-Za-z]{3}) (\d{4})", raw)) and m[1].lower() in MONTH_NAMES:
        y, mo = int(m[2]), MONTH_NAMES[m[1].lower()]
    else:
        raise ValueError(f"unreadable period {raw!r}")
    if not 1 <= mo <= 12:
        raise ValueError(f"month {mo} out of range")
    return date(y, mo, 1)


def parse_isrc(raw: str) -> str:
    code = raw.replace("-", "").strip().upper()
    if not ISRC_RE.match(code):
        raise ValueError(f"malformed ISRC {raw!r}")
    return code


def parse_plays(raw: str) -> int:
    text = raw.replace(",", "").strip()
    if not text.isdigit():
        raise ValueError(f"plays {raw!r} is not a count")
    return int(text)


def checksum(r: LegacyUsage) -> str:
    key = "|".join([r.legacy_id, r.service, r.period_raw, r.isrc_raw, r.plays_raw, str(r.payout_cents)])
    return hashlib.sha256(key.encode()).hexdigest()


def sync() -> dict:
    counts = {"inserted": 0, "updated": 0, "unchanged": 0, "quarantined": 0}
    with transaction.atomic():
        existing = {u.legacy_id: u for u in Usage.objects.all()}
        for r in LegacyUsage.objects.order_by("legacy_id"):
            digest = checksum(r)
            try:
                fields = {"service": r.service, "period": parse_period(r.period_raw), "isrc": parse_isrc(r.isrc_raw),
                          "plays": parse_plays(r.plays_raw), "legacy_payout_cents": r.payout_cents}
            except ValueError as e:
                Quarantine.objects.update_or_create(legacy_id=r.legacy_id,
                                                    defaults={"reason": str(e), "source_checksum": digest})
                counts["quarantined"] += 1
                continue
            Quarantine.objects.filter(legacy_id=r.legacy_id).delete()
            cur = existing.get(r.legacy_id)
            if cur is None:
                Usage.objects.create(legacy_id=r.legacy_id, source_checksum=digest, **fields)
                counts["inserted"] += 1
            elif cur.source_checksum != digest:
                for k, v in fields.items():
                    setattr(cur, k, v)
                cur.source_checksum = digest
                cur.save()
                counts["updated"] += 1
            else:
                counts["unchanged"] += 1
        SyncRun.objects.create(**counts)
    return counts


def reconcile() -> dict:
    legacy_sums = {r.legacy_id: checksum(r) for r in LegacyUsage.objects.all()}
    new_sums = dict(Usage.objects.values_list("legacy_id", "source_checksum"))
    quarantined = set(Quarantine.objects.values_list("legacy_id", flat=True))
    changed = sorted(i for i in new_sums if i in legacy_sums and legacy_sums[i] != new_sums[i])
    missing = sorted(i for i in legacy_sums if i not in new_sums and i not in quarantined)
    orphaned = sorted(i for i in new_sums if i not in legacy_sums)
    return {"legacy_rows": len(legacy_sums), "migrated_rows": len(new_sums), "quarantined": sorted(quarantined),
            "changed_since_sync": changed, "not_yet_migrated": missing, "orphaned_in_new": orphaned,
            "in_sync": not (changed or missing)}


def largest_remainder(total: int, weights: list[int]) -> list[int]:
    """Split whole cents in proportion to weights so the parts always add back to total."""
    wsum = sum(weights)
    if wsum == 0:
        return [0] * len(weights)
    base = [total * w // wsum for w in weights]
    order = sorted(range(len(weights)), key=lambda i: (-(total * weights[i] % wsum), i))
    for i in order[: total - sum(base)]:
        base[i] += 1
    return base


def compute(rows: list[tuple[str, str, int]], owners: dict[str, list[tuple[str, int]]],
            revenue: dict[str, int]) -> dict:
    """rows: (service, isrc, plays). Returns owner -> (cents, usage_count) plus the pool it was drawn from."""
    by_service: dict[str, list[tuple[str, int]]] = defaultdict(list)
    for service, code, plays in rows:
        by_service[service].append((code, plays))
    totals: dict[str, int] = defaultdict(int)
    counts: dict[str, int] = defaultdict(int)
    pool = 0
    for service, items in by_service.items():
        pool += revenue[service]
        shares = largest_remainder(revenue[service], [p for _, p in items])
        for (code, _), cents in zip(items, shares, strict=True):
            split = owners.get(code)
            if not split:
                totals[ESCROW] += cents
                counts[ESCROW] += 1
                continue
            for (owner, _), part in zip(split, largest_remainder(cents, [pct for _, pct in split]), strict=True):
                totals[owner] += part
                counts[owner] += 1
    return {"pool": pool, "totals": dict(totals), "counts": dict(counts)}


def _classify(totals: dict[str, int]) -> tuple[dict[str, str], int, int, int]:
    status = {}
    paid = held = escrow = 0
    for owner, cents in totals.items():
        if owner == ESCROW:
            status[owner], escrow = "escrow", escrow + cents
        elif cents < MIN_PAYOUT_CENTS:
            status[owner], held = "held", held + cents
        else:
            status[owner], paid = "paid", paid + cents
    return status, paid, held, escrow


def _owners() -> dict[str, list[tuple[str, int]]]:
    out: dict[str, list[tuple[str, int]]] = defaultdict(list)
    for o in Ownership.objects.order_by("isrc", "-pct", "owner"):
        out[o.isrc].append((o.owner, o.pct))
    return out


def input_checksum(period: date) -> str:
    h = hashlib.sha256(RULE_VERSION.encode())
    usages = Usage.objects.filter(period=period).order_by("legacy_id")
    for lid, cs in usages.values_list("legacy_id", "source_checksum"):
        h.update(f"{lid}:{cs};".encode())
    for o in Ownership.objects.order_by("isrc", "owner"):
        h.update(f"{o.isrc}:{o.owner}:{o.pct};".encode())
    return h.hexdigest()


def allocate(period: date) -> tuple[AllocRun | None, bool]:
    rows = list(Usage.objects.filter(period=period).values_list("service", "isrc", "plays").order_by("legacy_id"))
    if not rows:
        return None, False
    digest = input_checksum(period)
    existing = AllocRun.objects.filter(period=period, input_checksum=digest).first()
    if existing:
        return existing, False
    revenue = {s: legacy.REVENUE_CENTS[s] for s in {r[0] for r in rows}}
    out = compute(rows, _owners(), revenue)
    status, paid, held, escrow = _classify(out["totals"])
    if paid + held + escrow != out["pool"]:
        raise AssertionError("allocation does not add up to the pool")
    with transaction.atomic():
        run = AllocRun.objects.create(period=period, input_checksum=digest, rule_version=RULE_VERSION,
                                      pool_cents=out["pool"], paid_cents=paid, held_cents=held, escrow_cents=escrow)
        Line.objects.bulk_create(
            Line(run=run, owner=o, amount_cents=c, status=status[o], usage_count=out["counts"][o])
            for o, c in sorted(out["totals"].items()))
    return run, True


def allocate_all() -> dict:
    created, runs = 0, []
    for period in sorted(set(Usage.objects.values_list("period", flat=True))):
        run, new = allocate(period)
        created += new
        runs.append({"period": period.isoformat(), "run": run.id, "created": new, "pool_cents": run.pool_cents,
                     "paid_cents": run.paid_cents, "held_cents": run.held_cents, "escrow_cents": run.escrow_cents,
                     "adds_up": run.paid_cents + run.held_cents + run.escrow_cents == run.pool_cents})
    return {"runs": runs, "new_runs": created}


def latest_runs() -> list[AllocRun]:
    seen, out = set(), []
    for r in AllocRun.objects.all():
        if r.period not in seen:
            seen.add(r.period)
            out.append(r)
    return sorted(out, key=lambda r: r.period)


def is_stale(run: AllocRun) -> bool:
    return run.input_checksum != input_checksum(run.period)


def parity() -> dict:
    """The old system paid each play row to the first owner and rounded every row on its own; compare per owner."""
    first = {}
    for code, owner, _ in legacy.ownership_rows():
        first.setdefault(code, owner)
    old: dict[str, int] = defaultdict(int)
    for isrc, cents in Usage.objects.values_list("isrc", "legacy_payout_cents"):
        old[first.get(isrc, ESCROW)] += cents
    new: dict[str, int] = defaultdict(int)
    for run in latest_runs():
        for line in run.lines.all():
            new[line.owner] += line.amount_cents
    owners = sorted(set(old) | set(new))
    rows = [{"owner": o, "legacy_cents": old.get(o, 0), "new_cents": new.get(o, 0),
             "diff_cents": new.get(o, 0) - old.get(o, 0)} for o in owners]
    pool = sum(r.pool_cents for r in latest_runs())
    return {"owners": rows, "pool_cents": pool, "legacy_total_cents": sum(old.values()),
            "new_total_cents": sum(new.values()), "legacy_drift_cents": sum(old.values()) - pool,
            "new_drift_cents": sum(new.values()) - pool}


def scale(n: int) -> dict:
    """Run the same allocation rules over n synthetic usage rows to show the cost curve and the invariant."""
    n = max(1000, min(n, 120_000))
    owners: dict[str, list[tuple[str, int]]] = {}
    for i in range(2000):
        code = f"USSCL26{i:05d}"
        owners[code] = [(f"S{i % 400:03d}", 100)] if i % 5 else [(f"S{i % 400:03d}", 70), (f"S{(i + 1) % 400:03d}", 30)]
    services = legacy.SERVICES
    rows = [(services[i % 3], f"USSCL26{(i * 31) % 2050:05d}", (i * 7919) % 5000 + 1) for i in range(n)]
    revenue = {s: legacy.REVENUE_CENTS[s] * (n // 60 + 1) for s in services}
    t0 = time.perf_counter()
    out = compute(rows, owners, revenue)
    elapsed = time.perf_counter() - t0
    status, paid, held, escrow = _classify(out["totals"])
    return {"usage_rows": n, "owners_paid": sum(1 for s in status.values() if s == "paid"),
            "owners_held": sum(1 for s in status.values() if s == "held"), "pool_cents": out["pool"],
            "paid_cents": paid, "held_cents": held, "escrow_cents": escrow,
            "adds_up": paid + held + escrow == out["pool"], "seconds": round(elapsed, 3)}
