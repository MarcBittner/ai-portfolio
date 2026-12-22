"""One visitor's release day: candidates, traffic colour, incident and review."""

from statistics import median

from . import gate, spec, telemetry

BASELINE = {"error_percent": 0.02, "p95_ms": 840}
# Fault that only appears under production traffic: share of requests failing.
FAULT_SHARE = 0.12
FAULT_STEP = "account_summary"

CANDIDATES = {
    "4.12.0": {
        "note": "New account summary layout", "error_percent": 0.02, "p95_ms": 1130,
        "synthetic_passed": True, "synthetic_detail": "4 of 4 steps passed",
        "rollback_rehearsed": True, "lead_hours": 52, "fault": False,
    },
    "4.12.1": {
        "note": "Layout with the slow query fixed", "error_percent": 0.03,
        "p95_ms": 870, "synthetic_passed": True,
        "synthetic_detail": "4 of 4 steps passed", "rollback_rehearsed": False,
        "lead_hours": 6, "fault": True,
    },
}

# (day of window, lead time hours, failed, minutes to restore)
DEPLOY_HISTORY = [
    (1, 70, False, 0), (4, 49, False, 0), (7, 61, True, 62), (8, 5, False, 0),
    (11, 44, False, 0), (15, 58, False, 0), (18, 39, False, 0), (22, 47, False, 0),
    (25, 36, False, 0),
]


class Conflict(Exception):
    pass


class Day:
    def __init__(self) -> None:
        self.buckets = telemetry.history()
        self.candidates = {k: dict(v) for k, v in CANDIDATES.items()}
        self.results: dict[str, dict] = {}
        self.live = {"blue": "4.11.3", "green": None, "traffic": "blue"}
        self.deploys = list(DEPLOY_HISTORY)
        self.clock = 9 * 60
        self.timeline: list[tuple[str, str]] = []
        self.incident: dict | None = None
        self.review: dict | None = None
        self.log("Version 4.11.3 is serving all traffic on blue.")

    def log(self, text: str) -> None:
        self.timeline.append((f"{self.clock // 60:02d}:{self.clock % 60:02d}", text))

    def advance(self, buckets: int, fault: bool = False) -> None:
        for _ in range(buckets):
            b = telemetry.normal(len(self.buckets))
            if fault:
                b.errors[FAULT_STEP] = int(b.total * FAULT_SHARE)
            self.buckets.append(b)
            self.clock += telemetry.BUCKET_MIN

    def budget_remaining(self) -> float:
        return min(telemetry.budget(self.buckets, o)["budget_remaining_percent"]
                   for o in spec.load()["objectives"])

    def _candidate(self, version: str) -> dict:
        if version not in self.candidates:
            raise Conflict(f"unknown build {version}")
        return self.candidates[version]

    def run_gate(self, version: str) -> dict:
        result = gate.evaluate(self._candidate(version), BASELINE,
                               self.budget_remaining(), spec.load()["release_gate"])
        self.results[version] = result
        failed = [c["name"].lower() for c in result["checks"] if not c["ok"]]
        self.log(f"Gate {'passed' if result['passed'] else 'blocked'} {version}"
                 + (f": {', '.join(failed)}." if failed else "."))
        return result

    def rehearse_rollback(self, version: str) -> None:
        self._candidate(version)["rollback_rehearsed"] = True
        self.results.pop(version, None)
        self.log(f"Rollback of {version} rehearsed in pre-production.")

    def promote(self, version: str) -> None:
        c = self._candidate(version)
        if not self.results.get(version, {}).get("passed"):
            raise Conflict("The gate has not passed for this build.")
        if self.live["traffic"] == "green":
            raise Conflict("Green is already serving traffic.")
        self.live.update(green=version, traffic="green")
        self.log(f"Traffic moved to green ({version}).")
        self.advance(2, fault=c["fault"])
        firing = [a for a in telemetry.alerts(self.buckets, spec.load())
                  if a["action"] == "page"]
        self.deploys.append((28, c["lead_hours"], bool(firing), 0))
        if firing:
            step = telemetry.worst_step(self.buckets)
            self.incident = {"version": version, "alert": firing[0], "step": step,
                             "started": self.clock - 10, "paged": self.clock,
                             "restored": None}
            self.review = None
            self.log(f"On-call paged: error budget burning "
                     f"{firing[0]['long_burn']}x over 1 hour.")

    def rollback(self) -> None:
        if self.live["traffic"] != "green":
            raise Conflict("Blue is already serving traffic.")
        self.results.pop(self.live["green"], None)
        self.live["traffic"] = "blue"
        self.log("Traffic moved back to blue (4.11.3).")
        inc = self.incident
        if inc and inc["restored"] is None:
            self.advance(1, fault=self.candidates[inc["version"]]["fault"])
            self.advance(1)
            inc["restored"] = self.clock
            day, lead, failed, _ = self.deploys[-1]
            self.deploys[-1] = (day, lead, failed, self.clock - inc["started"])
            self.log("Five-minute burn is back to normal: page cleared.")

    def write_review(self) -> None:
        inc = self.incident
        if not inc or inc["restored"] is None:
            raise Conflict("There is no restored incident to review yet.")
        journey = spec.load()
        step = next(s for s in journey["steps"] if s["id"] == inc["step"])
        spent = sum(sum(b.errors.values()) for b in self.buckets[-4:])
        total = sum(b.total for b in self.buckets[-telemetry.WINDOW_BUCKETS:])
        allowed = total * (1 - journey["objectives"][0]["target"] / 100)
        self.review = {
            "title": f"Blameless review: {step['name'].lower()} errors after "
                     f"{inc['version']}",
            "impact": f"{spent:,} failed requests, {100 * spent / allowed:.0f}% of the "
                      f"28-day availability budget, restored in "
                      f"{inc['restored'] - inc['started']} minutes.",
            "why_the_gate_passed": "The synthetic used one test account with few "
                                   "accounts, and pre-production load was too low to "
                                   f"exhaust the {step['depends_on']} connections.",
            "backlog": [
                f"Add a synthetic user with many accounts to the {step['name'].lower()} "
                "step.",
                f"Add a canary stage that holds 5% of traffic on green and reads the "
                f"{step['depends_on']} error rate before the full switch.",
                "Runbook: roll back first, then diagnose, when fast burn follows a "
                "switch within 30 minutes.",
            ],
        }
        self.log("Blameless review filed with three backlog items.")

    def dora(self) -> dict:
        failed = [d for d in self.deploys if d[2]]
        restored = [d[3] for d in failed if d[3]]
        return {
            "deploys_28d": len(self.deploys),
            "deploys_per_week": round(len(self.deploys) / 4, 1),
            "lead_time_hours_median": median(d[1] for d in self.deploys),
            "change_failure_rate_percent": round(100 * len(failed) / len(self.deploys)),
            "time_to_restore_minutes_median": median(restored) if restored else 0,
        }

    def status_update(self) -> list[tuple[str, str]]:
        objective = spec.load()["objectives"][0]
        b = telemetry.budget(self.buckets, objective)
        open_incident = self.incident and self.incident["restored"] is None
        if open_incident:
            blocked = (f"{self.incident['version']} is failing customers on account "
                       "summary. Rollback is the next action.")
        else:
            held = [v for v, r in self.results.items() if not r["passed"]]
            blocked = (f"Held at the gate: {', '.join(held)}." if held
                       else "Nothing is blocked.")
        if self.review:
            nxt = "Canary stage and a heavier synthetic user before the next switch."
        elif self.incident:
            nxt = "Hold the blameless review."
        else:
            nxt = "Release the next build through the gate."
        green = self.live["traffic"] == "green"
        return [
            ("Promised", f"{objective['target']}% of account access requests succeed "
                         "over 28 days."),
            ("Delivered", f"{b['compliance']}% so far. "
                          f"{b['budget_remaining_percent']:.0f}% of the allowance for "
                          "failures is left."),
            ("Shipped", f"Version {self.live['green'] if green else self.live['blue']} "
                        "is serving customers."),
            ("Blocked", blocked),
            ("Next", nxt),
        ]

    def snapshot(self) -> dict:
        journey = spec.load()
        firing = telemetry.alerts(self.buckets, journey)
        step_errors = {s["id"]: 0 for s in journey["steps"]}
        for bucket in self.buckets[-6:]:
            for step, n in bucket.errors.items():
                step_errors[step] += n
        trend = [round(telemetry.burn_rate(self.buckets[:len(self.buckets) - i],
                                           journey["objectives"][0], 5), 1)
                 for i in range(23, -1, -1)]
        return {
            "journey": {k: journey[k] for k in
                        ("title", "owner", "window_days", "runbook")},
            "steps": [dict(s, errors_30m=step_errors[s["id"]]) for s in journey["steps"]],
            "objectives": [
                dict(o, **telemetry.budget(self.buckets, o),
                     burn_1h=round(telemetry.burn_rate(self.buckets, o, 60), 1))
                for o in journey["objectives"]
            ],
            "alerts": firing,
            "burn_trend": trend,
            "live": self.live,
            "candidates": [
                {"version": v, "note": c["note"],
                 "rollback_rehearsed": c["rollback_rehearsed"],
                 "gate": self.results.get(v)}
                for v, c in self.candidates.items()
            ],
            "incident": self.incident,
            "review": self.review,
            "dora": self.dora(),
            "update": self.status_update(),
            "timeline": self.timeline,
        }
