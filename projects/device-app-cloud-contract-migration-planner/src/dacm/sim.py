"""Expected-value model of a shared-contract migration across device firmware, mobile app and cloud."""
from dataclasses import dataclass

HORIZON = 20
SESSIONS = 100_000
FW_RATE, APP_RATE = 0.22, 0.15
FW_FORCE, APP_FORCE = 0.88, 0.95
SAFE_PCT = 1.0

CAUSES = {
    "cloud_serves_v2_to_v1_reader": "Cloud sends the v2 workout-program shape; no adapter for clients that only read v1",
    "cloud_contracted_v1": "Cloud stopped serving v1 while firmware 3.0 or app 7.0 installs were still in the field",
    "local_pairing_v2_writer_v1_reader": "Machine and phone talk directly: one writes v2, the other reads only v1; no cloud adapter helps",
}


@dataclass(frozen=True)
class Plan:
    write_week: int = 4
    contract_week: int = 4
    adapter: bool = False
    ota_floor_week: int = 0
    app_floor_week: int = 0

    def clamped(self) -> "Plan":
        w = min(max(self.write_week, 1), HORIZON)
        c = min(max(self.contract_week, w), HORIZON)
        return Plan(w, c, self.adapter, min(max(self.ota_floor_week, 0), HORIZON), min(max(self.app_floor_week, 0), HORIZON))


def _step(d: dict, older: list[str], latest: str, rate: float, force_to: float | None) -> None:
    for v in older:
        m = d[v] * (force_to if force_to is not None and v == older[0] else rate)
        d[v] -= m
        d[latest] += m


def simulate(plan: Plan) -> dict:
    p = plan.clamped()
    fw = {"3.0": 1.0, "3.1": 0.0, "3.2": 0.0}
    app = {"7.0": 1.0, "7.1": 0.0, "7.2": 0.0}
    weeks = []
    for w in range(1, HORIZON + 1):
        fw_latest = "3.2" if w >= p.write_week else "3.1"
        app_latest = "7.2" if w >= p.write_week else "7.1"
        fw_old = [v for v in fw if v < fw_latest]
        app_old = [v for v in app if v < app_latest]
        _step(fw, fw_old, fw_latest, FW_RATE, FW_FORCE if w == p.ota_floor_week else None)
        _step(app, app_old, app_latest, APP_RATE, APP_FORCE if w == p.app_floor_week else None)
        v1_any = 1 - (1 - fw["3.0"]) * (1 - app["7.0"])
        causes = {k: 0.0 for k in CAUSES}
        if w >= p.write_week and not p.adapter:
            causes["cloud_serves_v2_to_v1_reader"] = v1_any
        if p.adapter and w >= p.contract_week:
            causes["cloud_contracted_v1"] = v1_any
        if w >= p.write_week:
            causes["local_pairing_v2_writer_v1_reader"] = fw["3.2"] * app["7.0"] + app["7.2"] * fw["3.0"]
        total = min(1.0, sum(causes.values()))
        weeks.append({
            "week": w,
            "fw": {k: round(v * 100, 1) for k, v in fw.items()},
            "app": {k: round(v * 100, 1) for k, v in app.items()},
            "v1_only_pct": round(v1_any * 100, 2),
            "broken_pct": round(total * 100, 2),
            "broken_sessions": round(total * SESSIONS),
            "causes": {k: round(v * 100, 2) for k, v in causes.items()},
        })
    return _report(p, weeks)


def _report(p: Plan, weeks: list[dict]) -> dict:
    peak = max(weeks, key=lambda x: x["broken_pct"])
    bad = [w["week"] for w in weeks if w["broken_pct"] > SAFE_PCT]
    safe_contract = next((w["week"] for w in weeks if w["v1_only_pct"] <= SAFE_PCT and w["week"] >= p.write_week), None)
    totals: dict[str, int] = {}
    for w in weeks:
        for k, v in w["causes"].items():
            totals[k] = totals.get(k, 0) + round(v / 100 * SESSIONS)
    groups = sorted(
        ({"cause": k, "meaning": CAUSES[k], "sessions": n} for k, n in totals.items() if n), key=lambda g: -g["sessions"]
    )
    blocking = []
    if bad:
        blocking.append(f"{len(bad)} week(s) above {SAFE_PCT:.0f}% of sessions failing; peak {peak['broken_pct']}% in week {peak['week']}")
    if p.contract_week < (safe_contract or HORIZON + 1) and p.adapter:
        blocking.append(
            f"v1 is dropped in week {p.contract_week} but v1-only installs only fall under {SAFE_PCT:.0f}% in week {safe_contract}"
        )
    if not p.adapter:
        blocking.append("no cloud adapter: every v1-only client breaks the week the cloud moves to v2")
    return {
        "plan": p.__dict__, "weeks": weeks, "verdict": "blocked" if bad else "approved",
        "blocking": blocking, "peak_week": peak["week"], "peak_broken_pct": peak["broken_pct"],
        "weeks_over_threshold": bad, "earliest_safe_contract_week": safe_contract,
        "failure_groups": groups, "sessions_per_week": SESSIONS, "threshold_pct": SAFE_PCT,
    }


def best_plan() -> dict:
    best = None
    for floor in range(1, 7):
        for write in range(floor + 1, floor + 5):
            for contract in range(write, HORIZON + 1):
                r = simulate(Plan(write, contract, True, floor, floor))
                if r["verdict"] == "approved":
                    key = (contract, write, floor)
                    if best is None or key < best[0]:
                        best = (key, r)
                    break
    assert best is not None
    return best[1]
