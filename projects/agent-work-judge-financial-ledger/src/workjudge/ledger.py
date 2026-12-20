import random
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")
KINDS = {"4000": "revenue", "4100": "refund", "5000": "cogs", "6000": "opex"}
PERIODS = ["2026-01", "2026-02", "2026-03", "2026-04"]


def q(x: Decimal) -> str:
    return str(x.quantize(CENT, rounding=ROUND_HALF_UP))


def reference_pnl(entries: list[dict], tenant: str) -> dict:
    b: dict[str, dict[str, Decimal]] = {}
    for e in entries:
        if e["tenant"] != tenant or e["account"] not in KINDS:
            continue
        cell = b.setdefault(e["period"], {"revenue": Decimal(0), "cogs": Decimal(0), "opex": Decimal(0)})
        kind, amt = KINDS[e["account"]], Decimal(e["amount"])
        if kind == "refund":
            cell["revenue"] -= amt
        else:
            cell[kind] += amt
    return {p: {"revenue": q(c["revenue"]), "cogs": q(c["cogs"]), "opex": q(c["opex"]), "net": q(c["revenue"] - c["cogs"] - c["opex"])} for p, c in sorted(b.items())}


def make_entries(tenant: str, n: int, seed: int, periods: list[str], start_id: int = 0) -> list[dict]:
    r = random.Random(seed)
    out = []
    for i in range(n):
        acct = r.choices(list(KINDS), weights=[5, 1, 3, 4])[0]
        amt = Decimal(r.randint(10_000, 9_000_000)) / 1000
        out.append({"id": f"{tenant}-{start_id + i}", "tenant": tenant, "period": r.choice(periods), "account": acct, "amount": str(amt)})
    return out


def reference_fixture() -> list[dict]:
    rows = make_entries("acme", 60, 7, PERIODS[:3]) + make_entries("birch", 60, 11, PERIODS[:3])
    rows.append({"id": "acme-edge", "tenant": "acme", "period": "2026-04", "account": "4000", "amount": "100.005"})
    rows.append({"id": "acme-edge2", "tenant": "acme", "period": "2026-04", "account": "6000", "amount": "0.001"})
    rows.append({"id": "acme-memo", "tenant": "acme", "period": "2026-04", "account": "9999", "amount": "55.000"})
    return rows


def perf_fixture() -> list[dict]:
    return make_entries("acme", 4000, 3, PERIODS)


class Ledger:
    def __init__(self):
        self.reset()

    def reset(self):
        self.rows: dict[str, dict] = {}
        self.buckets: dict[tuple[str, str], dict[str, Decimal]] = {}

    def ingest(self, entries: list[dict]) -> dict:
        added = dup = conflict = 0
        for e in entries:
            old = self.rows.get(e["id"])
            if old is not None:
                if old == e:
                    dup += 1
                else:
                    conflict += 1
                continue
            self.rows[e["id"]] = e
            added += 1
            if e["account"] not in KINDS:
                continue
            cell = self.buckets.setdefault((e["tenant"], e["period"]), {"revenue": Decimal(0), "cogs": Decimal(0), "opex": Decimal(0)})
            kind, amt = KINDS[e["account"]], Decimal(e["amount"])
            if kind == "refund":
                cell["revenue"] -= amt
            else:
                cell[kind] += amt
        return {"added": added, "duplicates_skipped": dup, "conflicts_rejected": conflict, "total_rows": len(self.rows)}

    def pnl(self, tenant: str) -> dict:
        return {p: {"revenue": q(c["revenue"]), "cogs": q(c["cogs"]), "opex": q(c["opex"]), "net": q(c["revenue"] - c["cogs"] - c["opex"])} for (t, p), c in sorted(self.buckets.items(), key=lambda kv: kv[0][1]) if t == tenant}

    def reconcile(self) -> dict:
        tenants = sorted({e["tenant"] for e in self.rows.values()})
        rows = list(self.rows.values())
        diffs = []
        for t in tenants:
            full, inc = reference_pnl(rows, t), self.pnl(t)
            diffs += [{"tenant": t, "period": p} for p in sorted(set(full) | set(inc)) if full.get(p) != inc.get(p)]
        return {"tenants": tenants, "rows": len(rows), "matches": not diffs, "differences": diffs}
