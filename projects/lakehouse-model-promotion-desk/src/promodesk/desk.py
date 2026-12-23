import json
import os
import sqlite3
import threading
from pathlib import Path

import mlflow
import numpy as np
from mlflow import MlflowClient
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from . import data

MODEL = "main.delivery.late_parcel_risk"
START_WEEK = 10
CALL_SHARE = 0.20
BASE = ["distance_km", "stops_before", "load_factor", "region_late_rate_4w"]
HUB = ["new_hub", "new_hub_km"]
RECIPES = {
    "recent": {"label": "Last 4 weeks, with hub features", "features": BASE + HUB, "weeks": 4},
    "leaky": {"label": "Last 4 weeks, plus the delivery scan delay", "features": BASE + HUB + ["scan_delay_min"],
              "weeks": 4},
    "refit": {"label": "Original weeks 2 to 8, refitted", "features": BASE, "weeks": None},
}
KNOWN_AT_DISPATCH = set(BASE + HUB)
DRIFT_COLUMNS = {"distance_km": "Run distance", "stops_before": "Stops before this parcel",
                 "load_factor": "Van load", "new_hub": "Share from the new hub"}


class Refused(Exception):
    pass


def psi(expected: np.ndarray, actual: np.ndarray) -> float:
    if len(np.unique(expected)) <= 2 or len(np.unique(actual)) <= 2:
        edges = np.array([-np.inf, 0.5, np.inf])
    else:
        edges = np.unique(np.quantile(expected, np.linspace(0, 1, 11)))
        edges[0], edges[-1] = -np.inf, np.inf
    e = np.clip(np.histogram(expected, edges)[0] / len(expected), 1e-4, None)
    a = np.clip(np.histogram(actual, edges)[0] / len(actual), 1e-4, None)
    return float(np.sum((a - e) * np.log(a / e)))


def caught(y: np.ndarray, p: np.ndarray) -> float:
    """Share of late parcels found when dispatch can only call the riskiest CALL_SHARE."""
    top = np.argsort(-p)[: int(len(p) * CALL_SHARE)]
    return float(y[top].sum() / max(1, y.sum()))


class Desk:
    def __init__(self, state: Path):
        state.mkdir(parents=True, exist_ok=True)
        self.state = state.resolve()
        self.lock = threading.RLock()
        self.db = self.state / "lakehouse.db"
        self.file = self.state / "desk.json"
        os.environ.setdefault("MLFLOW_DISABLE_TELEMETRY", "true")
        uri = f"sqlite:///{self.state / 'mlflow.db'}"
        mlflow.set_tracking_uri(uri)
        mlflow.set_registry_uri(uri)
        self.client = MlflowClient()
        if not self.db.exists():
            data.build(self.db)
        exp = self.client.get_experiment_by_name("late-parcel-risk")
        self.experiment = exp.experiment_id if exp else self.client.create_experiment(
            "late-parcel-risk", artifact_location=(self.state / "artifacts").as_uri())
        self.cache: dict[str, object] = {}
        if not self.file.exists():
            first = self._train("first", BASE, range(2, data.TRAINED_THROUGH + 1), "First release")
            self.client.set_registered_model_alias(MODEL, "champion", first)
            self.client.set_model_version_tag(MODEL, first, "first_release", "yes")
            self._save({"week": START_WEEK, "previous": None, "log": [], "gates": None})

    def _load(self) -> dict:
        return json.loads(self.file.read_text())

    def _save(self, s: dict) -> None:
        self.file.write_text(json.dumps(s))

    def _rows(self, weeks, features):
        cols = ", ".join(features)
        marks = ",".join("?" * len(weeks))
        with sqlite3.connect(self.db) as db:
            got = db.execute(
                f"SELECT {cols}, late FROM order_features WHERE week IN ({marks}) ORDER BY parcel_id", list(weeks)
            ).fetchall()
        a = np.array(got, dtype=float)
        return a[:, :-1], a[:, -1]

    def _train(self, recipe: str, features: list[str], weeks, label: str) -> str:
        x, y = self._rows(list(weeks), features)
        model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=500)).fit(x, y)
        span = f"{min(weeks)} to {max(weeks)}"
        with mlflow.start_run(experiment_id=self.experiment, run_name=f"{recipe} weeks {span}") as run:
            mlflow.log_params({"recipe": recipe, "label": label, "weeks": span, "features": ",".join(features)})
            mlflow.log_metric("training_auc", roc_auc_score(y, model.predict_proba(x)[:, 1]))
            info = mlflow.sklearn.log_model(
                model, name="model", pip_requirements=["scikit-learn"], serialization_format="cloudpickle")
        try:
            self.client.create_registered_model(MODEL)
        except mlflow.exceptions.MlflowException:
            pass
        v = self.client.create_model_version(MODEL, info.model_uri, run.info.run_id)
        return str(v.version)

    def _version(self, version: str) -> dict:
        v = self.client.get_model_version(MODEL, version)
        run = self.client.get_run(v.run_id)
        return {"version": str(v.version), "run_id": v.run_id, "label": run.data.params["label"],
                "weeks": run.data.params["weeks"], "features": run.data.params["features"].split(","),
                "training_auc": round(run.data.metrics["training_auc"], 3)}

    def _alias(self, name: str) -> str | None:
        v = dict(self.client.get_registered_model(MODEL).aliases).get(name)
        return None if v is None else str(v)

    def _predict(self, version: str, week: int):
        if version not in self.cache:
            self.cache[version] = mlflow.sklearn.load_model(f"models:/{MODEL}/{version}")
        x, y = self._rows([week], self._version(version)["features"])
        return y, self.cache[version].predict_proba(x)[:, 1]

    def _score(self, version: str, week: int) -> dict:
        y, p = self._predict(version, week)
        with sqlite3.connect(self.db) as db:
            regions = np.array([r[0] for r in db.execute(
                "SELECT region FROM parcels WHERE week=? ORDER BY parcel_id", (week,))])
        worst = min((caught(y[regions == r], p[regions == r]), r) for r in data.REGIONS)
        return {"auc": round(float(roc_auc_score(y, p)), 3), "caught": round(caught(y, p), 3),
                "expected_vs_actual": round(float(abs(p.mean() - y.mean())), 3),
                "worst_region": worst[1], "worst_region_caught": round(worst[0], 3)}

    def _drift(self, week: int) -> list[dict]:
        out = []
        for col, label in DRIFT_COLUMNS.items():
            base, _ = self._rows(list(range(2, data.TRAINED_THROUGH + 1)), [col])
            now, _ = self._rows([week], [col])
            value = psi(base[:, 0], now[:, 0])
            out.append({"column": col, "label": label, "then": round(float(base.mean()), 2),
                        "now": round(float(now.mean()), 2), "psi": round(value, 3),
                        "status": "drifted" if value > 0.25 else "watch" if value > 0.1 else "stable"})
        return out

    def next_week(self) -> None:
        with self.lock:
            s = self._load()
            if s["week"] >= data.LAST_WEEK:
                raise Refused("That was the last week of sample data. Press Reset.")
            s["week"] += 1
            s["gates"] = None
            self._save(s)

    def train(self, recipe: str) -> None:
        with self.lock:
            if recipe not in RECIPES:
                raise Refused("Unknown training recipe.")
            r = RECIPES[recipe]
            s = self._load()
            week = s["week"]
            # The latest week is held back so the gates test on parcels the challenger never saw.
            weeks = range(week - r["weeks"], week) if r["weeks"] else range(2, data.TRAINED_THROUGH + 1)
            v = self._train(recipe, r["features"], weeks, r["label"])
            self.client.set_registered_model_alias(MODEL, "challenger", v)
            s["gates"] = None
            s["log"].append(f"Week {week}: trained version {v} ({r['label']}).")
            self._save(s)

    def _gates(self, champion: str, challenger: str, week: int) -> dict:
        a, b = self._score(champion, week), self._score(challenger, week)
        extra = sorted(set(self._version(challenger)["features"]) - KNOWN_AT_DISPATCH)
        checks = [
            {"name": "Every input is known when the van leaves", "passed": not extra,
             "detail": f"Uses {', '.join(extra)}, recorded on the road" if extra else "No later columns used"},
            {"name": "Catches more late parcels with the same calls", "passed": b["caught"] >= a["caught"] + 0.02,
             "detail": f"{b['caught']:.0%} against {a['caught']:.0%}, needs 2 points more"},
            {"name": "Predicted late rate is close to the real one", "passed": b["expected_vs_actual"] <= 0.05,
             "detail": f"Off by {b['expected_vs_actual'] * 100:.1f} points, limit 5"},
            {"name": "No region is left behind", "passed": b["worst_region_caught"] >= a["worst_region_caught"] - 0.02,
             "detail": f"Weakest region {b['worst_region']}: {b['worst_region_caught']:.0%}, "
                       f"champion's weakest {a['worst_region_caught']:.0%}"},
        ]
        return {"week": week, "champion": champion, "challenger": challenger, "champion_scores": a,
                "challenger_scores": b, "checks": checks, "passed": all(c["passed"] for c in checks)}

    def run_gates(self) -> None:
        with self.lock:
            s = self._load()
            champion, challenger = self._alias("champion"), self._alias("challenger")
            if not challenger:
                raise Refused("Train a challenger first.")
            s["gates"] = self._gates(champion, challenger, s["week"])
            verdict = "passed" if s["gates"]["passed"] else "failed"
            s["log"].append(f"Week {s['week']}: version {challenger} {verdict} the release gates.")
            self._save(s)

    def promote(self) -> None:
        with self.lock:
            s = self._load()
            g = s["gates"]
            if not g or g["challenger"] != self._alias("challenger") or g["week"] != s["week"]:
                raise Refused("Run the release gates on this week first.")
            if not g["passed"]:
                raise Refused("A release gate failed, so this version cannot go live.")
            s["previous"] = g["champion"]
            self.client.set_registered_model_alias(MODEL, "champion", g["challenger"])
            self.client.delete_registered_model_alias(MODEL, "challenger")
            s["log"].append(f"Week {s['week']}: version {g['challenger']} became champion.")
            self._save(s)

    def rollback(self) -> None:
        with self.lock:
            s = self._load()
            if not s["previous"]:
                raise Refused("There is no earlier release to go back to.")
            self.client.set_registered_model_alias(MODEL, "champion", s["previous"])
            s["log"].append(f"Week {s['week']}: rolled back to version {s['previous']}.")
            s["previous"], s["gates"] = None, None
            self._save(s)

    def reset(self) -> None:
        with self.lock:
            versions = self.client.search_model_versions(f"name='{MODEL}'")
            first = next(str(v.version) for v in versions
                         if self.client.get_model_version(MODEL, str(v.version)).tags.get("first_release"))
            self.client.set_registered_model_alias(MODEL, "champion", first)
            if self._alias("challenger"):
                self.client.delete_registered_model_alias(MODEL, "challenger")
            for v in versions:
                if str(v.version) != first:
                    self.client.delete_model_version(MODEL, str(v.version))
                    self.client.delete_run(v.run_id)
            self.cache.clear()
            self._save({"week": START_WEEK, "previous": None, "log": [], "gates": None})

    def _note(self, s: dict, history: list, drift: list, champion: dict) -> str:
        week = s["week"]
        now, start = history[-1]["caught"], history[0]["caught"]
        moved = [d["label"].lower() for d in drift if d["status"] == "drifted"]
        lines = [(f"Week {week}. With calls to the riskiest {CALL_SHARE:.0%} of parcels, version "
                  f"{champion['version']} now finds {now:.0%} of the late ones (week 9: {start:.0%}).")]
        lines.append(f"Inputs that have moved since training: {', '.join(moved)}." if moved
                     else "The inputs still look like the training weeks.")
        g = s["gates"]
        if g and g["challenger"] != champion["version"]:
            failed = [c["name"].lower() for c in g["checks"] if not c["passed"]]
            lines.append(
                f"Recommendation: keep version {champion['version']}. Version {g['challenger']} failed: "
                f"{'; '.join(failed)}." if failed else
                f"Recommendation: release version {g['challenger']}. It passed all four gates on week {week}, "
                f"and version {champion['version']} stays registered for rollback.")
        elif g:
            lines.append(f"Version {champion['version']} is live. Watch next week's result before closing the change.")
        elif moved:
            lines.append("Next step: train a challenger on recent weeks and test it before changing anything.")
        else:
            lines.append("No change needed this week.")
        return "\n\n".join(lines)

    def view(self) -> dict:
        with self.lock:
            s = self._load()
            champion = self._version(self._alias("champion"))
            challenger = self._alias("challenger")
            history = [{"week": w, **self._score(champion["version"], w)}
                       for w in range(data.TRAINED_THROUGH + 1, s["week"] + 1)]
            drift = self._drift(s["week"])
            versions = sorted((self._version(str(v.version))
                               for v in self.client.search_model_versions(f"name='{MODEL}'")),
                              key=lambda v: int(v["version"]))
            return {"model": MODEL, "week": s["week"], "hub_opens": data.HUB_OPENS, "parcels": data.PER_WEEK,
                    "champion": champion, "challenger": self._version(challenger) if challenger else None,
                    "history": history, "drift": drift, "versions": versions, "gates": s["gates"],
                    "can_rollback": bool(s["previous"]), "log": s["log"][-8:][::-1],
                    "note": self._note(s, history, drift, champion), "feature_sql": data.SQL,
                    "recipes": {k: v["label"] for k, v in RECIPES.items()}}
