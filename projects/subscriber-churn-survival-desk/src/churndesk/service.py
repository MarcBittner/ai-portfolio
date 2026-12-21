from __future__ import annotations

import threading
from datetime import UTC, datetime

import numpy as np

from . import data, models

N = 8000
ACTIONS = {
    "price": "Value offer: 20% off the next two boxes",
    "variety": "Menu refresh: chef spotlight and a rotated menu in the weekly email",
    "delivery": "Delivery make-good: credit the late box and flag the route to operations",
    "life": "Pause-instead-of-cancel: offer a 2-4 week pause with an auto-resume date",
}


def pct(v: float) -> float:
    return round(float(v) * 100, 1)


class Desk:
    def __init__(self):
        self.lock = threading.Lock()
        self.world = data.generate(11, N)
        self.registry: list[dict] = []
        self.active = models.train(self.world, "v1")
        self.train_x = models.feature_matrix(self.world["panel"])
        self.log("v1", "promoted", "first model, trained on the launch cohort", self.active.metrics)
        self.live = self._batch("none")
        self.scenario = "none"
        self.matrix = models.lifecycle_matrix(self.world)
        self._initial = (self.world, self.active, self.train_x, self.matrix, list(self.registry))

    def log(self, version, event, note, metrics):
        self.registry.append({"version": version, "event": event, "note": note, "metrics": metrics, "at": datetime.now(UTC).strftime("%H:%M:%S UTC")})

    def _batch(self, scenario: str) -> dict:
        w = data.generate(500 + len(self.registry), 6000, data.SHIFTS[scenario])
        return w

    def current(self):
        w = self.live
        cid, x, y = models.pooled(w)
        return w, cid, x, y

    def overview(self) -> dict:
        km = models.kaplan_meier(self.world)
        return {
            "customers": N,
            "weeks": data.WEEKS,
            "km": km,
            "median_weeks": next((i for i, v in enumerate(km) if v <= 0.5), None),
            "states": list(data.STATES),
            "matrix": [[round(float(v), 3) for v in r] for r in self.matrix],
            "model": {"version": self.active.version, **self.active.metrics},
        }

    def at_risk(self, limit: int = 10) -> list[dict]:
        w = self.live
        cid, x, _ = models.snapshot(w, 10)
        risk = models.churn_within(self.active.risk, x)
        order = np.argsort(-risk)[:limit]
        return [self.customer_row(w, int(cid[i]), x[i], float(risk[i])) for i in order]

    def customer_row(self, w, c, x, risk) -> dict:
        reason_p = self.active.reason.predict_proba(np.log1p(np.abs(x.reshape(1, -1))))[0]
        reason = data.REASONS[int(np.argmax(reason_p))]
        pc, pt = models.predict_uplift(self.active, x.reshape(1, -1))
        uplift = float(pc[0] - pt[0])
        seg = models.segment(float(pc[0]), uplift)
        gain = uplift * data.MARGIN
        give = seg == "persuadable" and gain > data.OFFER_COST
        state = int(data.lifecycle_state(np.array([x[1]]))[0])
        row = np.zeros(4)
        row[state] = 1
        ahead = row @ np.linalg.matrix_power(self.matrix, 4)
        surv = models.survival_curve(self.active.hazard, x)
        if give:
            action = ACTIONS[reason] if reason == "price" else ACTIONS[reason] + " + 20% offer"
        elif seg == "sleeping dog":
            action = "No incentive: an offer would raise this customer's churn risk"
        elif seg == "sure thing":
            action = "No incentive: likely to stay anyway"
        elif seg == "lost cause":
            action = "No incentive: offer does not move this customer; keep light lifecycle messaging"
        else:
            action = ACTIONS[reason].split(":")[0] + " (message only, offer not worth its cost)"
        return {
            "id": f"C{c:04d}",
            "risk_4w": pct(risk),
            "state": data.STATES[state],
            "state_in_4w": {s: pct(v) for s, v in zip(data.STATES, ahead, strict=True)},
            "survival": [round(float(v), 3) for v in surv],
            "signals": {
                "skips_4w": int(x[1]),
                "late_4w": int(x[2]),
                "support_4w": int(x[3]),
                "repeat_rate": round(float(x[4]), 2),
                "deal_views_4w": int(x[6]),
                "tenure_weeks": int(x[0]),
            },
            "reason": reason,
            "reason_probability": {r: pct(p) for r, p in zip(data.REASONS, reason_p, strict=True)},
            "uplift_pp": round(uplift * 100, 1),
            "churn_if_untouched": pct(pc[0]),
            "segment": seg,
            "offer_net_value": round(gain - data.OFFER_COST, 2),
            "action": action,
        }

    def uplift_table(self) -> dict:
        n = self.world["n"]
        te = np.arange(int(n * 0.75), n)
        cid, x, tflag, gone = models.uplift_data(self.world, te)
        pc, pt = models.predict_uplift(self.active, x)
        risk = models.churn_within(self.active.risk, x)
        score = {"offer everyone": np.zeros(len(x)), "highest churn risk": risk, "highest modelled uplift": pc - pt}
        out = []
        for name, s in score.items():
            order = np.arange(len(s)) if name == "offer everyone" else np.argsort(-s)[: int(len(s) * 0.3)]
            t, c = tflag[order], ~tflag[order]
            kept_t = 1 - gone[order][t].mean()
            kept_c = 1 - gone[order][c].mean()
            inc = (kept_t - kept_c) * 100
            net = (kept_t - kept_c) * data.MARGIN - data.OFFER_COST
            out.append(
                {
                    "targeting": name,
                    "offered_pct": 100 if name == "offer everyone" else 30,
                    "extra_retained_per_100_offers": round(float(inc), 1),
                    "net_dollars_per_offer": round(float(net), 2),
                }
            )
        by_reason = []
        reasons = self.world["reason"][cid]
        for i, r in enumerate(data.REASONS):
            m = reasons == i
            t, c = tflag[m], ~tflag[m]
            by_reason.append({"reason": r, "measured_effect_pp": round(float((gone[m][c].mean() - gone[m][t].mean()) * 100), 1), "customers": int(m.sum())})
        return {"experiment_week": data.EXPERIMENT_WEEK, "policies": out, "by_reason": by_reason, "offer_cost": data.OFFER_COST, "margin": data.MARGIN}

    def monitoring(self) -> dict:
        w, cid, x, y = self.current()
        pr = models.churn_within(self.active.risk, x)
        live = {
            "scenario": self.scenario,
            "scenario_label": data.SHIFTS[self.scenario].label,
            "auc": round(float(models.roc_auc_score(y, pr)), 3),
            "brier": round(float(models.brier_score_loss(y, pr)), 4),
            "mean_predicted": round(float(pr.mean()), 3),
            "mean_actual": round(float(y.mean()), 3),
        }
        rep = models.drift_report(self.train_x, models.feature_matrix(w["panel"]))
        alarms = [r["feature"] for r in rep if r["status"] == "drift"]
        miscal = abs(live["mean_predicted"] - live["mean_actual"]) > 0.03
        return {"model": self.active.version, "live": live, "psi": rep, "alert": bool(alarms) or miscal, "alarms": alarms, "miscalibrated": miscal, "registry": self.registry[-8:]}

    def set_drift(self, scenario: str) -> dict:
        with self.lock:
            self.scenario = scenario
            self.live = self._batch(scenario)
        return self.monitoring()

    def reset(self) -> dict:
        with self.lock:
            self.world, self.active, self.train_x, self.matrix, reg = self._initial
            self.registry = list(reg)
            self.scenario = "none"
            self.live = self._batch("none")
        return self.monitoring()

    def retrain(self) -> dict:
        with self.lock:
            w = self.live
            ver = f"v{len([r for r in self.registry if r['event'] in ('promoted', 'rejected')]) + 1}"
            cand = models.train(w, ver)
            ids = np.arange(int(w["n"] * 0.75), w["n"])
            old = models.evaluate(self.active, w, ids)
            new = cand.metrics
            wins = new["brier"] < old["brier"] and (new["auc"] or 0) >= (old["auc"] or 0) - 0.01
            if wins:
                self.log(ver, "promoted", f"Brier {old['brier']} -> {new['brier']} on the same held-out customers", new)
                self.active = cand
                self.train_x = models.feature_matrix(w["panel"])
                self.world = w
                self.matrix = models.lifecycle_matrix(w)
                self.live = self._batch(self.scenario)
            else:
                self.log(ver, "rejected", f"Brier {new['brier']} vs {old['brier']}: not better, {self.active.version} stays", new)
            return {"promoted": bool(wins), "candidate": new, "incumbent": old, "monitoring": self.monitoring()}


_desk: Desk | None = None
_build = threading.Lock()


def desk() -> Desk:
    global _desk
    with _build:
        if _desk is None:
            _desk = Desk()
    return _desk
