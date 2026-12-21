from .models import LegacyUsage, Ownership

SERVICES = ["webcast", "simulcast", "background"]
REVENUE_CENTS = {"webcast": 1_000_000, "simulcast": 400_000, "background": 250_000}
OWNERS = ["O01", "O02", "O03", "O04", "O05", "O06"]
RECORDINGS = 18
UNMATCHED = "USZZZ2600099"
MONTHS = [(2026, 7), (2026, 8), (2026, 9)]
MON = {7: "Jul", 8: "Aug", 9: "Sep"}
BAD_ROWS = {6: ("period_raw", "13/2026"), 14: ("plays_raw", "n/a")}


def isrc(i: int) -> str:
    return f"USRLT26{i + 1:05d}"


def ownership_rows() -> list[tuple[str, str, int]]:
    rows = []
    for i in range(RECORDINGS):
        if i % 6 == 5:
            rows += [(isrc(i), OWNERS[i % 6], 60), (isrc(i), OWNERS[(i + 1) % 6], 40)]
        else:
            rows.append((isrc(i), OWNERS[i % 6], 100))
    return rows


def _plays(i: int) -> int:
    return (i * 37 + 11) % 900 + 100


def _period_raw(i: int, y: int, m: int) -> str:
    return [f"{y}-{m:02d}", f"{m:02d}/{y}", f"{MON[m]} {y}"][i % 3]


def _isrc_raw(i: int, code: str) -> str:
    return [code, f"{code[:2]}-{code[2:5]}-{code[5:7]}-{code[7:]}", code.lower()][i % 3]


def _legacy_payout(i: int, service: str, plays: int, service_total: int) -> int:
    return round(REVENUE_CENTS[service] * plays / service_total)


def _rows() -> list[dict]:
    rows = []
    for i in range(60):
        y, m = MONTHS[i % 3]
        service = SERVICES[(i // 3) % 3]
        code = UNMATCHED if i == 19 else isrc((i * 7) % RECORDINGS)
        rows.append({
            "legacy_id": f"U{i + 1:04d}", "shard": "east" if i % 2 == 0 else "west", "service": service,
            "period_raw": _period_raw(i, y, m), "isrc_raw": _isrc_raw(i, code),
            "plays_raw": f"{_plays(i):,}" if i % 4 == 0 else str(_plays(i)), "payout_cents": 0,
        })
    for i, (field, value) in BAD_ROWS.items():
        rows[i][field] = value
    totals: dict[tuple[str, str], int] = {}
    for i, r in enumerate(rows):
        key = (r["service"], MONTHS[i % 3][1])
        totals[key] = totals.get(key, 0) + _plays(i)
    for i, r in enumerate(rows):
        r["payout_cents"] = _legacy_payout(i, r["service"], _plays(i), totals[(r["service"], MONTHS[i % 3][1])])
    return rows


def seed() -> None:
    LegacyUsage.objects.all().delete()
    LegacyUsage.objects.bulk_create(LegacyUsage(**r) for r in _rows())
    if not Ownership.objects.exists():
        Ownership.objects.bulk_create(Ownership(isrc=a, owner=b, pct=c) for a, b, c in ownership_rows())


def apply_legacy_writes() -> bool:
    """Four edited rows, two new filings, one purged row: what the old system does while the migration runs."""
    if LegacyUsage.objects.filter(legacy_id="U0061").exists():
        return False
    for lid in ("U0002", "U0004", "U0008", "U0010"):
        r = LegacyUsage.objects.get(pk=lid)
        r.plays_raw = str(int(r.plays_raw.replace(",", "")) + 250)
        r.save()
    base = _rows()
    for n, src in enumerate((base[0], base[1]), start=61):
        LegacyUsage.objects.create(**{**src, "legacy_id": f"U{n:04d}", "plays_raw": "420"})
    LegacyUsage.objects.filter(legacy_id="U0060").delete()
    return True
