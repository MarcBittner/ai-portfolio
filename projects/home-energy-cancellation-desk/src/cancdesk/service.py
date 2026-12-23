from __future__ import annotations

import threading

from . import contracts, data, metrics, model


class Conflict(Exception):
    pass


class Desk:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        self.history = data.history()
        self.open = data.open_projects()
        self.recent: list[dict] = []
        self.feed: dict | None = None
        train, self.old_holdout = model.split(self.history)
        self.champion = model.Model("v1", train)
        self.challenger: model.Model | None = None
        self.called: set[str] = set()

    def numbers(self) -> dict:
        return metrics.report(self.history + self.open)

    def calls(self, capacity: int, save_rate: float) -> dict:
        risk = self.champion.predict(self.open)
        ranked = sorted(zip(self.open, risk), key=lambda pair: -pair[1] * pair[0]["value"])
        top = ranked[:capacity]
        return {
            "model": self.champion.version,
            "holdout": self.champion.score(self.holdout()),
            "open": len(self.open),
            "expected_cancellations": round(float(sum(risk))),
            "kept_value": round(float(sum(p * r["value"] for r, p in top)) * save_rate),
            "random_kept_value": round(
                float(sum(p * r["value"] for r, p in ranked)) * capacity / len(ranked) * save_rate),
            "rows": [{
                "id": r["id"], "region": r["region"], "product": r["product"], "stage": r["stage"],
                "value": r["value"], "risk": round(100 * float(p)), "reasons": self.champion.reasons(r),
                "called": r["id"] in self.called,
            } for r, p in top],
        }

    def mark_called(self, project_id: str) -> None:
        if project_id not in {r["id"] for r in self.open}:
            raise KeyError(project_id)
        self.called.add(project_id)

    def holdout(self) -> list[dict]:
        return model.split(self.recent)[1] if self.recent else self.old_holdout

    def health(self) -> dict:
        out = {"version": self.champion.version, "trained_on": self.champion.trained_on,
               "at_launch": self.champion.score(self.old_holdout) if self.champion.version == "v1" else None,
               "loaded": bool(self.recent), "drift": [], "now": None, "challenger": None, "gate": None}
        if not self.recent:
            return out
        holdout = self.holdout()
        out["drift"] = model.drift(self.history, self.recent)
        out["now"] = self.champion.score(holdout)
        if self.challenger:
            score = self.challenger.score(holdout)
            gain = round(score["auc"] - out["now"]["auc"], 3)
            ok = gain >= model.MIN_GAIN and score["brier"] <= out["now"]["brier"]
            out["challenger"] = {"version": self.challenger.version, "trained_on": self.challenger.trained_on, **score}
            out["gate"] = {"passes": ok, "gain": gain, "needed": model.MIN_GAIN}
        return out

    def load_recent(self) -> None:
        self.recent = data.recent()

    def retrain(self) -> None:
        if not self.recent:
            raise Conflict("Load the recent projects first.")
        newer, _ = model.split(self.recent)
        # Recent projects only: the relationship changed, so older rows teach the old one.
        self.challenger = model.Model("v2", newer)

    def promote(self) -> None:
        state = self.health()
        if not state["gate"]:
            raise Conflict("There is no retrained model to promote.")
        if not state["gate"]["passes"]:
            raise Conflict("The retrained model does not beat the live one by enough.")
        assert self.challenger
        self.champion, self.challenger = self.challenger, None

    def load_feed(self) -> None:
        if self.feed:
            raise Conflict("The partner file is already loaded. Reset to load it again.")
        accepted, held, results = contracts.check(data.partner_feed(), {r["id"] for r in self.history + self.open})
        before = self.numbers()["cancellation"][-1]
        self.history = self.history + accepted
        after = self.numbers()["cancellation"][-1]
        self.feed = {"accepted": len(accepted), "held": held, "rules": results,
                     "rate_before": before["rate"], "rate_after": after["rate"]}

    def data_checks(self) -> dict:
        return self.feed or {"accepted": None, "held": [], "rules": contracts.check([], set())[2]}
