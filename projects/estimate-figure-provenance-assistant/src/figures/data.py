"""Synthetic estimate history. Money is integer cents; quantities are whole units."""

from dataclasses import dataclass

MARKUP_BP = 1100  # overhead and profit, basis points of direct cost
CONTINGENCY_BP = 300
STALE_AFTER = "2026-02-01"  # a unit cost priced before this date is flagged


@dataclass(frozen=True)
class Line:
    id: str
    trade: str
    csi: str
    desc: str
    qty: int
    unit: str
    unit_cents: int
    priced: str


@dataclass(frozen=True)
class Estimate:
    id: str
    name: str
    kind: str
    version: int
    lines: tuple[Line, ...]


def _l(eid: str, n: int, trade: str, csi: str, desc: str, qty: int, unit: str, dollars: float, priced: str) -> Line:
    return Line(f"{eid}-{n:02d}", trade, csi, desc, qty, unit, round(dollars * 100), priced)


def _build() -> dict[str, Estimate]:
    out: dict[str, Estimate] = {}

    def add(eid, name, kind, version, rows):
        key = eid if version == 1 and eid != "E2" else f"{eid}v{version}"
        out[key] = Estimate(eid, name, kind, version, tuple(_l(key, i + 1, *r) for i, r in enumerate(rows)))

    add("E1", "Riverside Medical Pavilion", "hospital", 1, [
        ("drywall", "09 21 16", "Gypsum board assemblies", 42000, "SF", 4.85, "2026-03-10"),
        ("concrete", "03 30 00", "Cast-in-place concrete", 3100, "CY", 312.00, "2026-03-10"),
        ("steel", "05 12 00", "Structural steel framing", 410, "TON", 3650.00, "2026-02-02"),
        ("hvac", "23 05 00", "Air handling and ductwork", 42000, "SF", 38.20, "2026-03-10"),
        ("electrical", "26 05 00", "Power and lighting", 42000, "SF", 29.40, "2026-03-10")])
    add("E2", "Northgate Hospital Tower", "hospital", 1, [
        ("drywall", "09 21 16", "Gypsum board assemblies", 118500, "SF", 5.10, "2026-04-18"),
        ("concrete", "03 30 00", "Cast-in-place concrete", 9800, "CY", 318.00, "2026-04-18"),
        ("steel", "05 12 00", "Structural steel framing", 1850, "TON", 3400.00, "2025-06-20"),
        ("hvac", "23 05 00", "Air handling and ductwork", 118500, "SF", 36.00, "2025-06-20"),
        ("electrical", "26 05 00", "Power and lighting", 118500, "SF", 28.10, "2026-04-18")])
    add("E2", "Northgate Hospital Tower", "hospital", 2, [
        ("drywall", "09 21 16", "Gypsum board assemblies", 118500, "SF", 5.10, "2026-04-18"),
        ("concrete", "03 30 00", "Cast-in-place concrete", 9800, "CY", 318.00, "2026-04-18"),
        ("steel", "05 12 00", "Structural steel framing", 1850, "TON", 3950.00, "2026-09-30"),
        ("hvac", "23 05 00", "Air handling and ductwork", 118500, "SF", 41.50, "2026-09-30"),
        ("electrical", "26 05 00", "Power and lighting", 118500, "SF", 28.10, "2026-04-18"),
        ("electrical", "26 32 00", "Emergency generator and transfer switches", 2, "EA", 385000.00, "2026-09-30")])
    add("E3", "Harbor Regional Hospital Wing", "hospital", 1, [
        ("drywall", "09 21 16", "Gypsum board assemblies", 76200, "SF", 4.95, "2026-01-22"),
        ("concrete", "03 30 00", "Cast-in-place concrete", 5200, "CY", 309.00, "2026-01-22"),
        ("steel", "05 12 00", "Structural steel framing", 760, "TON", 3580.00, "2026-01-22"),
        ("hvac", "23 05 00", "Air handling and ductwork", 76200, "SF", 37.40, "2026-01-22"),
        ("electrical", "26 05 00", "Power and lighting", 76200, "SF", 28.60, "2026-01-22")])
    add("E4", "Cedar Ridge Elementary", "school", 1, [
        ("drywall", "09 21 16", "Gypsum board assemblies", 61000, "SF", 3.40, "2026-02-14"),
        ("concrete", "03 30 00", "Cast-in-place concrete", 2400, "CY", 285.00, "2026-02-14"),
        ("hvac", "23 05 00", "Air handling and ductwork", 61000, "SF", 24.80, "2026-02-14"),
        ("electrical", "26 05 00", "Power and lighting", 61000, "SF", 17.90, "2026-02-14")])
    add("E5", "Parkside Office Block", "office", 1, [
        ("drywall", "09 21 16", "Gypsum board assemblies", 88000, "SF", 3.15, "2026-05-05"),
        ("concrete", "03 30 00", "Cast-in-place concrete", 4100, "CY", 295.00, "2026-05-05"),
        ("steel", "05 12 00", "Structural steel framing", 640, "TON", 3450.00, "2026-05-05"),
        ("hvac", "23 05 00", "Air handling and ductwork", 88000, "SF", 21.60, "2026-05-05"),
        ("electrical", "26 05 00", "Power and lighting", 88000, "SF", 16.30, "2026-05-05")])
    return out


ESTIMATES = _build()
TRADES = ("drywall", "concrete", "steel", "hvac", "electrical")
KINDS = ("hospital", "school", "office")


def latest(eid: str) -> Estimate:
    versions = [e for e in ESTIMATES.values() if e.id == eid]
    if not versions:
        raise KeyError(eid)
    return max(versions, key=lambda e: e.version)


def version(eid: str, v: int) -> Estimate:
    for e in ESTIMATES.values():
        if e.id == eid and e.version == v:
            return e
    raise KeyError(f"{eid} v{v}")


def estimate_ids() -> list[str]:
    return sorted({e.id for e in ESTIMATES.values()})


def usd(cents: int) -> str:
    return f"${cents / 100:,.2f}" if abs(cents) < 100_000 else f"${round(cents / 100):,}"


PRIMARY_UNIT = {"drywall": "SF", "concrete": "CY", "steel": "TON", "hvac": "SF", "electrical": "SF"}
