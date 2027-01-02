"""Right figures, counted from the raw rows. Standard library only.

The bank's rules: late is 30 days or more behind, or no longer earning interest. A loan belongs to the
county of its main property. A balance is taken at a month end and is never added over months.
"""

import csv
from pathlib import Path

LATE_DAYS = 30


class Book:
    def __init__(self, data_dir: Path):
        with (data_dir / "loan_month.csv").open(newline="") as f:
            self.rows = list(csv.DictReader(f))
        self.county = {}
        with (data_dir / "property.csv").open(newline="") as f:
            for p in csv.DictReader(f):
                if p["is_main"] == "true":
                    if p["loan_id"] in self.county:
                        raise ValueError(f"two main properties: {p['loan_id']}")
                    self.county[p["loan_id"]] = p["county"]
        self.months = sorted({r["month_end"][:7] for r in self.rows})

    def loans(self, month: str, county: str | None = None, branch: str | None = None) -> list[dict]:
        out = []
        for row in self.rows:
            if row["month_end"][:7] != month:
                continue
            if county and self.county[row["loan_id"]] != county:
                continue
            if branch and row["branch"] != branch:
                continue
            days = int(row["days_late"])
            out.append({"loan_id": row["loan_id"], "branch": row["branch"], "county": self.county[row["loan_id"]],
                        "balance_cents": int(row["balance_cents"]), "days_late": days,
                        "late": days >= LATE_DAYS or row["nonaccrual"] == "true"})
        return out

    def _sum(self, measure: str, loans: list[dict]):
        total = late = 0
        for loan in loans:
            total += loan["balance_cents"]
            if loan["late"]:
                late += loan["balance_cents"]
        if measure == "balance":
            return total
        if measure == "late_balance":
            return late
        if measure == "late_share":
            return [late, total]
        raise ValueError(measure)

    def figure(self, ask: dict) -> dict:
        """{group: figure}. A share is the pair [late cents, all cents]. The group "all" means no split."""
        measure, split, period = ask["measure"], ask["split"], ask["period"]
        county, branch = ask.get("county"), ask.get("branch")
        if split == "month":
            return {m: self._sum(measure, self.loans(m, county, branch)) for m in self.months}
        loans = self.loans(period, county, branch)
        if split == "none":
            return {"all": self._sum(measure, loans)}
        groups = sorted({loan[split] for loan in loans})
        return {g: self._sum(measure, [x for x in loans if x[split] == g]) for g in groups}
