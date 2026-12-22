"""Invented services, their SLO windows and the production promotion gate."""

from copy import deepcopy

from .slo_gate import MIN_BUDGET, budget_remaining
from .templates import REQUIRED_JOBS

TEMPLATE = {"replicas": 3, "memory_mb": 1024, "log_retention_days": 365, "image_tags": "immutable"}
ALERTS = [("fast", "1h", "5m", 14.4, "page"), ("slow", "6h", "30m", 6.0, "ticket")]


def _service(name, team, target, live, staged, ratios, drift=None):
    return {"name": name, "team": team, "target": target, "latency_ms": 400, "live": live, "staged": staged,
            "previous": None, "error_ratio": ratios, "config": {**TEMPLATE, **(drift or {})},
            "jobs": {job: "passed" for job in REQUIRED_JOBS}, "tags": ["env", "service", "version"], "events": []}


def _ratios(month, six_hours, hour, half_hour, five_minutes):
    return {"30d": month, "6h": six_hours, "1h": hour, "30m": half_hour, "5m": five_minutes}


SEED = [
    _service("claims-intake-api", "intake", 99.9, "2.14.0", "2.15.0",
             _ratios(0.0003, 0.0002, 0.0002, 0.0001, 0.0001)),
    _service("eligibility-lookup", "benefits", 99.9, "5.2.1", "5.3.0",
             _ratios(0.0004, 0.0003, 0.0003, 0.0003, 0.0002),
             {"replicas": 2, "log_retention_days": 30}),
    _service("notice-delivery", "notices", 99.5, "1.9.0", None,
             _ratios(0.0031, 0.041, 0.094, 0.098, 0.102)),
    _service("document-upload", "intake", 99.5, "3.0.4", "3.1.0",
             _ratios(0.0044, 0.0021, 0.0018, 0.0015, 0.0012)),
]
SEED[2]["previous"] = "1.8.2"


class Platform:
    def __init__(self):
        self.reset()

    def reset(self):
        self.services = {s["name"]: deepcopy(s) for s in SEED}

    def add(self, name, team, target, latency_ms):
        if name in self.services:
            raise ValueError("A service with this name already exists.")
        if len(self.services) >= 20:
            raise ValueError("The sample platform is full. Press Reset sample data.")
        s = _service(name, team, target, None, "0.1.0", _ratios(0, 0, 0, 0, 0))
        s["latency_ms"] = latency_ms
        s["jobs"] = {job: "not run" for job in REQUIRED_JOBS}
        self.services[name] = s

    def view(self, name):
        s = self.services[name]
        allowed = 1 - s["target"] / 100
        ratios = s["error_ratio"]
        alerts = []
        for key, long, short, factor, route in ALERTS:
            burn_long, burn_short = ratios[long] / allowed, ratios[short] / allowed
            alerts.append({"name": f"{key} burn", "windows": f"{long} and {short}", "threshold": factor,
                           "burn_long": round(burn_long, 1), "burn_short": round(burn_short, 1), "route": route,
                           "firing": burn_long > factor and burn_short > factor})
        budget = budget_remaining(100 - ratios["30d"] * 100, s["target"])
        drift = [{"setting": k, "template": v, "production": s["config"][k]}
                 for k, v in TEMPLATE.items() if s["config"][k] != v]
        checks = self.checks(s, budget, alerts, drift)
        blocked = [c for c in checks if not c["ok"]]
        status = "nothing to promote" if not s["staged"] else "blocked" if blocked else "ready"
        return {**{k: s[k] for k in ("name", "team", "target", "latency_ms", "live", "staged", "previous",
                                     "jobs", "events")},
                "sli": round(100 - ratios["30d"] * 100, 3), "budget_left": budget, "alerts": alerts,
                "drift": drift, "checks": checks, "status": status}

    @staticmethod
    def checks(s, budget, alerts, drift):
        unpassed = [job for job, state in s["jobs"].items() if state != "passed"]
        firing = [a["name"] for a in alerts if a["firing"]]
        missing = [t for t in ("env", "service", "version") if t not in s["tags"]]
        return [
            {"check": "GitLab pipeline jobs passed", "ok": not unpassed,
             "detail": "all passed" if not unpassed else "not passed: " + ", ".join(unpassed)},
            {"check": f"Error budget at least {MIN_BUDGET:.0f}%", "ok": budget >= MIN_BUDGET,
             "detail": f"{budget}% left"},
            {"check": "No burn-rate alert firing", "ok": not firing,
             "detail": "quiet" if not firing else "firing: " + ", ".join(firing)},
            {"check": "Production matches the Terraform template", "ok": not drift,
             "detail": "no drift" if not drift else f"{len(drift)} settings changed by hand"},
            {"check": "Datadog tags env, service, version", "ok": not missing,
             "detail": "present" if not missing else "missing: " + ", ".join(missing)},
        ]

    def run_pipeline(self, name):
        s = self.services[name]
        s["jobs"] = {job: "passed" for job in REQUIRED_JOBS}
        s["events"].insert(0, "Pipeline passed (simulated).")

    def promote(self, name):
        view = self.view(name)
        if view["status"] != "ready":
            failed = [c["check"] for c in view["checks"] if not c["ok"]] or ["Nothing staged"]
            raise ValueError("Promotion refused: " + "; ".join(failed))
        s = self.services[name]
        s["previous"], s["live"], s["staged"] = s["live"], s["staged"], None
        s["events"].insert(0, f"Version {s['live']} promoted to production.")

    def reconcile(self, name):
        s = self.services[name]
        changed = [k for k, v in TEMPLATE.items() if s["config"][k] != v]
        s["config"] = dict(TEMPLATE)
        s["events"].insert(0, f"Terraform apply restored: {', '.join(changed) or 'nothing to change'}.")

    def fail_release(self, name):
        s = self.services[name]
        if not s["live"]:
            raise ValueError("This service has no production release yet.")
        allowed = 1 - s["target"] / 100
        ratios = s["error_ratio"]
        ratios.update({"5m": allowed * 30, "30m": allowed * 26, "1h": allowed * 20, "6h": allowed * 7})
        ratios["30d"] = min(1.0, ratios["30d"] + allowed * 0.4)
        s["events"].insert(0, f"Errors rising on version {s['live']}.")

    def roll_back(self, name):
        s = self.services[name]
        if not s["previous"]:
            raise ValueError("There is no earlier version to roll back to.")
        bad, s["live"], s["previous"] = s["live"], s["previous"], None
        calm = (1 - s["target"] / 100) * 0.3
        s["error_ratio"].update({k: calm for k in ("5m", "30m", "1h", "6h")})
        s["events"].insert(0, f"Rolled back from {bad} to {s['live']}.")
