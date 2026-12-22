"""Weekly load, dbt build, model registry, monitoring, release gate and rollback."""

import os
import shutil
import tempfile
import threading
from pathlib import Path

import duckdb
import numpy as np
from dbt.cli.main import dbtRunner

from . import model, world

DBT_DIR = Path(__file__).parent / "dbt"
DRIFT_LIMIT = 0.2
# a candidate may not lose more than this on any member group
SLICE_TOLERANCE = 0.01
TRAINING = {"all": "All loaded weeks", "new_weeks": "Only weeks since the season changed",
            "base": "Autumn weeks only"}
SLICES = [("All members", None), ("New members", "new"), ("Members with a dog", "dog")]


class Conflict(Exception):
    pass


class Desk:
    def __init__(self) -> None:
        self.dir = Path(tempfile.mkdtemp(prefix="trailrecs-"))
        self.db = str(self.dir / "trails.duckdb")
        self.lock = threading.RLock()
        self._dbt = dbtRunner()
        self.reset()

    def close(self) -> None:
        shutil.rmtree(self.dir, ignore_errors=True)

    def _sql(self, query: str, rows: list | None = None):
        with duckdb.connect(self.db) as con:
            if rows is not None:
                con.executemany(query, rows)
                return []
            cur = con.execute(query)
            return cur.fetchall() if cur.description else []

    def reset(self) -> None:
        with self.lock:
            # dbt keeps the database open in this process, so the file is reused, not deleted
            self._sql("drop schema if exists bronze cascade")
            self._sql("create schema bronze")
            self._sql("create table bronze.trails(trail_id int, name text, region text, distance_mi double,"
                      " gain_ft int, high_point_ft int, dogs_allowed boolean)")
            self._sql("create table bronze.members(member_id int, region text, usual_distance_mi double,"
                      " usual_gain_ft int, has_dog boolean, tenure text)")
            self._sql("create table bronze.conditions(week text, region text, snow_line_ft int)")
            self._sql("create table bronze.recommendations(week text, event_id int, member_id int, trail_id int,"
                      " hiked int, distance double)")
            self._insert("bronze.trails", world.TRAILS)
            self._insert("bronze.members", world.MEMBERS)
            self.weeks: list[str] = []
            self.held: dict | None = None
            self.log: list[str] = []
            for week in world.WEEKS[:world.BASE_WEEKS]:
                self._stage(week, world.week_events(week))
            self.weeks = list(world.WEEKS[:world.BASE_WEEKS])
            self.run = self._build()
            x, y, _ = self._rows(self.weeks[:-1])
            self.models = [{"version": 1, "weights": model.train(x, y), "data": TRAINING["base"],
                            "weeks": f"{self.weeks[0]} to {self.weeks[-2]}"}]
            self.production = 1
            self.previous: int | None = None
            self.evaluation: dict | None = None
            self.log = ["Model v1 is in production."]

    def _insert(self, table: str, rows: list[tuple]) -> None:
        with duckdb.connect(self.db) as con:
            cols = list(zip(*rows))
            names = [f"c{i}" for i in range(len(cols))]
            batch = {n: np.array(c) for n, c in zip(names, cols)}  # noqa: F841 read by DuckDB
            con.execute(f"insert into {table} select {', '.join(names)} from batch")

    def _stage(self, week: str, events: list[tuple]) -> None:
        self._insert("bronze.conditions", [(week, region, world.SNOW_LINE[week]) for region in world.REGIONS])
        self._insert("bronze.recommendations", events)

    def _unstage(self, week: str) -> None:
        self._sql(f"delete from bronze.conditions where week = '{week}'")
        self._sql(f"delete from bronze.recommendations where week = '{week}'")

    def _build(self) -> dict:
        os.environ["TRAILS_DB"] = self.db
        result = self._dbt.invoke([
            "build", "--project-dir", str(DBT_DIR), "--profiles-dir", str(DBT_DIR), "--quiet",
            "--target-path", str(self.dir / "target"), "--log-path", str(self.dir / "logs"),
        ])
        if result.result is None:
            raise RuntimeError(f"dbt did not run: {result.exception}")
        tests = [n for n in result.result.results if n.node.resource_type == "test"]
        return {"ok": bool(result.success), "tests_total": len(tests),
                "tests_passed": sum(n.status == "pass" for n in tests),
                "failed": [{"test": n.node.name, "rows": n.failures} for n in tests if n.status == "fail"]}

    def _rows(self, weeks: list[str], group: str | None = None):
        where = "week in (" + ",".join(f"'{w}'" for w in weeks) + ")"
        where += {None: "", "new": " and tenure = 'new'", "dog": " and has_dog"}[group]
        with duckdb.connect(self.db) as con:
            data = con.execute(f"select {', '.join(model.FEATURES)}, hiked, week, member_id"
                               f" from main.fct_recommendation where {where} order by event_id").fetchnumpy()
        x = np.column_stack([np.asarray(data[f], dtype=float) for f in model.FEATURES])
        y = np.asarray(data["hiked"], dtype=float)
        key = np.asarray(data["member_id"], dtype=int) + 10000 * np.array([world.WEEKS.index(w) for w in data["week"]], dtype=int)
        return x, y, key

    def _model(self, version: int) -> dict:
        return self.models[version - 1]

    def load_week(self) -> None:
        with self.lock:
            if self.held:
                raise Conflict("A week is on hold. Convert it or reset before loading more.")
            if len(self.weeks) >= len(world.WEEKS):
                raise Conflict("No more weeks. Press Reset data to start again.")
            week = world.WEEKS[len(self.weeks)]
            events = world.week_events(week)
            if week == world.KM_WEEK:
                events = [(*e[:5], round(e[5] * 1.609344, 2)) for e in events]
            self._stage(week, events)
            run = self._build()
            if not run["ok"]:
                self.held = {"week": week, "rows": len(events), "failed": run["failed"]}
                self._held_events = events
                self._unstage(week)
                self._build()
                self.log.append(f"Week of {week} held: dbt test failed. Nothing reached monitoring or training.")
                return
            self.run = run
            self.weeks.append(week)
            self.evaluation = None
            self.log.append(f"Week of {week} loaded: {len(events):,} recommendations.")

    def convert_held(self) -> None:
        with self.lock:
            if not self.held:
                raise Conflict("No week is on hold.")
            week = self.held["week"]
            events = [(*e[:5], round(e[5] / 1.609344, 1)) for e in self._held_events]
            self._stage(week, events)
            self.run = self._build()
            self.weeks.append(week)
            self.held = None
            self.evaluation = None
            self.log.append(f"Week of {week} converted from km to miles and loaded.")

    def train(self, data: str) -> None:
        with self.lock:
            if data not in TRAINING:
                raise Conflict("Unknown training data.")
            since = self.weeks[world.BASE_WEEKS:]
            if not since:
                raise Conflict("Load a new week first: there is nothing new to learn from.")
            picked = {"all": self.weeks, "new_weeks": since, "base": self.weeks[:world.BASE_WEEKS - 1]}[data]
            x, y, key = self._rows(picked)
            keep = ~self._held_back(key)
            x, y = x[keep], y[keep]
            version = len(self.models) + 1
            weeks = f"{picked[0]} to {picked[-1]}" if len(picked) > 1 else picked[0]
            self.models.append({"version": version, "weights": model.train(x, y), "data": TRAINING[data],
                                "weeks": weeks})
            self.evaluation = None
            self.log.append(f"Candidate v{version} trained on: {TRAINING[data].lower()}.")

    def _held_back(self, keys: np.ndarray) -> np.ndarray:
        """Half the members of the latest week never train a model; they are what candidates are judged on."""
        latest = world.WEEKS.index(self.weeks[-1])
        return (keys // 10000 == latest) & (keys % 10000 % 2 == 0)

    def _holdout(self, group: str | None):
        x, y, key = self._rows([self.weeks[-1]], group)
        mask = self._held_back(key)
        return x[mask], y[mask], key[mask]

    def evaluate(self) -> None:
        with self.lock:
            version = len(self.models)
            if version == self.production or version == self.previous:
                raise Conflict("Train a candidate first.")
            prod, cand = self._model(self.production)["weights"], self._model(version)["weights"]
            slices = []
            for label, group in SLICES:
                x, y, key = self._holdout(group)
                a, b = model.hit_rate(prod, x, y, key), model.hit_rate(cand, x, y, key)
                slices.append({"slice": label, "production": round(a, 3), "candidate": round(b, 3),
                               "pass": b >= a - SLICE_TOLERANCE})
            better = slices[0]["candidate"] > slices[0]["production"]
            self.evaluation = {"version": version, "slices": slices,
                               "pass": better and all(s["pass"] for s in slices)}
            verdict = "passed" if self.evaluation["pass"] else "blocked by"
            self.log.append(f"Candidate v{version} {verdict} the release gate.")

    def promote(self) -> None:
        with self.lock:
            if not self.evaluation or not self.evaluation["pass"]:
                raise Conflict("Only a candidate that passed the release gate can be promoted.")
            self.previous, self.production = self.production, self.evaluation["version"]
            self.evaluation = None
            self.log.append(f"Model v{self.production} promoted. v{self.previous} is kept for rollback.")

    def rollback(self) -> None:
        with self.lock:
            if self.previous is None:
                raise Conflict("There is no earlier model to return to.")
            gone, self.production, self.previous = self.production, self.previous, None
            self.log.append(f"Rolled back from v{gone} to v{self.production}.")

    def monitor(self) -> dict:
        with self.lock:
            weights = self._model(self.production)["weights"]
            ref, _, _ = self._rows(self.weeks[:world.BASE_WEEKS - 1])
            history = []
            for week in self.weeks[world.BASE_WEEKS - 1:]:
                x, y, key = self._rows([week])
                drift = {f: model.psi(ref[:, i], x[:, i]) for i, f in enumerate(model.FEATURES)}
                worst = max(drift, key=drift.get)
                history.append({"week": week, "hit_rate": round(model.hit_rate(weights, x, y, key), 3),
                                "drift": round(drift[worst], 2), "feature": worst,
                                "snow_line_ft": world.SNOW_LINE[week]})
            latest, start = history[-1], history[0]["hit_rate"]
            drifted = latest["drift"] >= DRIFT_LIMIT
            trained_on_snow = self._model(self.production)["weights"][1 + model.FEATURES.index("above_snow_kft")] < -0.3
            return {"history": history, "baseline": start, "latest": latest, "drifted": drifted,
                    "needs_release": drifted and not trained_on_snow}

    def top_trails(self, region: str) -> list[dict]:
        """What the production model would put in front of a typical member this week."""
        week = self.weeks[-1]
        rows = [t for t in world.TRAILS if t[2] == region]
        x = np.array([[abs(t[3] - 5.0), abs(t[4] - 1200) / 1000, t[5] / 1000,
                       max(t[5] - world.SNOW_LINE[week], 0) / 1000, 0.0] for t in rows])
        s = model.scores(self._model(self.production)["weights"], x)
        return [{"name": rows[i][1], "miles": rows[i][3], "high_point_ft": rows[i][5],
                 "snowed_in": rows[i][5] > world.SNOW_LINE[week]} for i in np.argsort(-s)[:5]]

    def state(self) -> dict:
        with self.lock:
            return {
                "week": self.weeks[-1], "more": len(self.weeks) < len(world.WEEKS), "held": self.held,
                "run": self.run, "monitor": self.monitor(), "drift_limit": DRIFT_LIMIT,
                "production": self.production, "previous": self.previous, "evaluation": self.evaluation,
                "models": [{k: m[k] for k in ("version", "data", "weeks")} for m in self.models],
                "training": TRAINING, "top": {r: self.top_trails(r) for r in world.REGIONS},
                "log": list(reversed(self.log[-12:])),
            }
