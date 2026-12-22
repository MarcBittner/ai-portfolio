import copy

from . import data

MIN_BUDGET_LEFT = 25.0
MONTHS = 36


class Refused(ValueError):
    pass


def error_budget_left(client: dict) -> float:
    allowed = 100 - client["target"]
    used = 100 - client["actual"]
    return round(max(0.0, (allowed - used) / allowed) * 100, 1)


class Estate:
    def __init__(self) -> None:
        self.services = {s["id"]: copy.deepcopy(s) for s in data.SERVICES}
        self.clients = {c["id"]: dict(c) for c in data.CLIENTS}
        self.applied: set[str] = set()

    def _service(self, sid: str) -> dict:
        if sid not in self.services:
            raise KeyError(sid)
        return self.services[sid]

    def set_gate(self, sid: str, gate: str, done: bool) -> None:
        s = self._service(sid)
        if gate not in data.GATES:
            raise KeyError(gate)
        if s["done_month"] is not None:
            raise Refused(f"{s['name']} is already on AWS. Roll it back before changing its gates.")
        gates = [g for g in data.GATES if g in s["gates"] and g != gate]
        s["gates"] = gates + [gate] if done else gates

    def blockers(self, sid: str) -> list[str]:
        s = self._service(sid)
        out = [f"{label} is not done" for g, label in data.GATES.items() if g not in s["gates"]]
        for cid in s["clients"]:
            c = self.clients[cid]
            left = error_budget_left(c)
            if left < MIN_BUDGET_LEFT:
                out.append(f"{c['name']} has {left:g}% of its error budget left (needs {MIN_BUDGET_LEFT:g}%)")
        return out

    def cut_over(self, sid: str, exception: str = "") -> None:
        s = self._service(sid)
        if s["done_month"] is not None:
            raise Refused(f"{s['name']} is already on AWS.")
        missing = self.blockers(sid)
        gate_missing = [m for m in missing if m.endswith("is not done")]
        if gate_missing or (missing and len(exception.strip()) < 10):
            raise Refused("Cutover refused: " + "; ".join(missing) + ".")
        s["done_month"] = data.NOW
        s["exception"] = exception.strip() if missing else ""

    def roll_back(self, sid: str) -> None:
        s = self._service(sid)
        if s["done_month"] is None or s["done_month"] < data.NOW:
            raise Refused("Only a cutover made this month can be rolled back; Oracle capacity for older ones is gone.")
        s["done_month"] = None
        s["exception"] = ""

    def set_saving(self, key: str, applied: bool) -> None:
        if key not in {a["id"] for a in data.SAVINGS}:
            raise KeyError(key)
        self.applied.add(key) if applied else self.applied.discard(key)

    def cutover_month(self, s: dict, slip: int) -> int:
        if s["done_month"] is not None:
            return s["done_month"]
        return max(data.NOW, s["planned"] + slip)

    def months(self, slip: int, applied: set[str]) -> list[dict]:
        saving = sum(a["monthly"] for a in data.SAVINGS if a["id"] in applied)
        rows = []
        for m in range(1, MONTHS + 1):
            aws = data.BASE_AWS * (1 + data.BASE_GROWTH) ** (m - 1)
            oracle = 0.0
            for s in self.services.values():
                cut = self.cutover_month(s, slip)
                if m >= cut:
                    aws += s["aws"]
                # The cutover month is paid on both sides.
                if m <= cut:
                    oracle += s["oracle"]
            if m >= data.NOW:
                aws -= saving
            rows.append({"month": m, "aws": aws, "oracle": oracle})
        return rows

    def renewal_needed(self, slip: int) -> list[str]:
        return [s["name"] for s in self.services.values() if self.cutover_month(s, slip) > data.ORACLE_TERM_END]

    def forecast(self, slip: int = 0, applied: set[str] | None = None) -> list[dict]:
        applied = self.applied if applied is None else applied
        rows = self.months(slip, applied)
        renewal = data.ORACLE_RENEWAL if self.renewal_needed(slip) else 0
        out = []
        for y in data.YEARS:
            part = rows[y["first"] - 1 : y["first"] + 11]
            aws = sum(r["aws"] for r in part)
            oracle = sum(r["oracle"] for r in part) + (renewal if y["year"] == 3 else 0)
            shortfall = max(0.0, y["commit"] - aws)
            total = aws + shortfall + oracle
            out.append(
                {
                    "year": y["year"],
                    "commit": y["commit"],
                    "aws": round(aws),
                    "shortfall": round(shortfall),
                    "headroom": round(aws - y["commit"]),
                    "oracle": round(oracle),
                    "total": round(total),
                    "budget": y["budget"],
                    "variance": round(total - y["budget"]),
                }
            )
        return out

    def savings(self, slip: int) -> list[dict]:
        out = []
        for a in data.SAVINGS:
            without = self.forecast(slip, self.applied - {a["id"]})
            with_it = self.forecast(slip, self.applied | {a["id"]})
            real = sum(w["total"] - v["total"] for w, v in zip(without, with_it, strict=True))
            on_paper = a["monthly"] * (MONTHS - data.NOW + 1)
            out.append({**a, "applied": a["id"] in self.applied, "on_paper": on_paper, "real": round(real)})
        return out

    def client_rows(self) -> list[dict]:
        out = []
        for c in self.clients.values():
            left = error_budget_left(c)
            ok = left >= MIN_BUDGET_LEFT and c["p95"] <= c["p95_target"]
            out.append(
                {
                    **c,
                    "budget_left": left,
                    "per_million": round(c["aws"] / c["txn_m"]),
                    "status": "Healthy" if ok else "Error budget spent",
                }
            )
        return out

    def snapshot(self, slip: int = 0) -> dict:
        services = []
        for s in self.services.values():
            cut = self.cutover_month(s, slip)
            done = s["done_month"] is not None
            services.append(
                {
                    **s,
                    "cut": cut,
                    "on_aws": done,
                    "can_roll_back": done and s["done_month"] >= data.NOW,
                    "blockers": [] if done else self.blockers(s["id"]),
                    "client_names": [self.clients[c]["name"] for c in s["clients"]],
                    "exception": s.get("exception", ""),
                }
            )
        return {
            "now": data.NOW,
            "slip": slip,
            "oracle_term_end": data.ORACLE_TERM_END,
            "oracle_renewal": data.ORACLE_RENEWAL,
            "renewal": self.renewal_needed(slip),
            "gates": data.GATES,
            "years": self.forecast(slip),
            "on_plan": self.forecast(0),
            "services": services,
            "savings": self.savings(slip),
            "clients": self.client_rows(),
        }
