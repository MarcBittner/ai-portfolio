"""The release pipeline: data checks, features, training, rolling backtest, gate, registry, endpoint."""

from __future__ import annotations

from dataclasses import dataclass, field

import lightgbm as lgb
import numpy as np

from .data import HISTORY_DAYS, HORIZON, LIVE_BLOCK, PRODUCTS, World, day_date, export_rows, quality_checks

FOLDS = 4
ROUNDS = 80
HALF_LIFE_DAYS = 60
MIN_IMPROVEMENT = 0.03
MAX_PRODUCT_WORSENING = 0.10
DRIFT_RATIO = 1.25
WASTE = np.array([p[2] for p in PRODUCTS])
SHORT = np.array([p[3] for p in PRODUCTS])
SERVICE_QUANTILE = float(np.mean(SHORT / (SHORT + WASTE)))

METHODS = {
    "seasonal": "Same weekday average (no training)",
    "ridge": "Ridge regression",
    "lgbm_mean": "LightGBM, average demand",
    "lgbm_quantile": f"LightGBM, {SERVICE_QUANTILE:.0%} quantile",
}


def features(world: World, product: int, day: int) -> list[float]:
    # Every lag is at least one horizon old, so a 14 day forecast never needs a value it does not have yet.
    history = world.units[product]
    lags = [history[day - k] for k in (14, 21, 28)]
    recent = float(history[day - 27 : day - 13].mean())
    older = float(history[day - 55 : day - 27].mean())
    angle = 2 * np.pi * day / 365.25
    return [
        product, day % 7, np.sin(angle), np.cos(angle), world.promo[product, day], world.price[product, day],
        *[lag / recent for lag in lags], recent, recent / older,
    ]


@dataclass
class Model:
    method: str
    train_end: int
    state: object = None

    def predict(self, world: World, days: range) -> np.ndarray:
        out = np.zeros((len(PRODUCTS), len(days)))
        for p in range(len(PRODUCTS)):
            if self.method == "seasonal":
                out[p] = [world.units[p, [d - 14, d - 21, d - 28]].mean() for d in days]
                continue
            x = np.array([features(world, p, d) for d in days])
            scale = x[:, -2]
            out[p] = scale * (self.state.predict(x) if self.method != "ridge" else _design(x) @ self.state)
        return np.maximum(out, 0)


def _design(x: np.ndarray) -> np.ndarray:
    weekday = np.eye(7)[x[:, 1].astype(int)]
    product = np.eye(len(PRODUCTS))[x[:, 0].astype(int)]
    return np.hstack([weekday, product, x[:, 2:9], x[:, 10:11]])


def train(world: World, method: str, train_end: int) -> Model:
    """Fit on days up to and including train_end. Targets are demand relative to the recent level."""
    if method == "seasonal":
        return Model(method, train_end)
    pairs = [(p, d) for p in range(len(PRODUCTS)) for d in range(60, train_end + 1)]
    x = np.array([features(world, p, d) for p, d in pairs])
    y = np.array([world.units[p, d] for p, d in pairs]) / x[:, -2]
    if method == "ridge":
        a = _design(x)
        return Model(method, train_end, np.linalg.solve(a.T @ a + np.eye(a.shape[1]), a.T @ y))
    params = {
        "objective": "quantile" if method == "lgbm_quantile" else "regression",
        "alpha": SERVICE_QUANTILE, "num_leaves": 15, "learning_rate": 0.07, "min_data_in_leaf": 30,
        "num_threads": 1, "verbosity": -1, "seed": 7, "deterministic": True,
    }
    weight = 0.5 ** (np.array([train_end - d for _, d in pairs]) / HALF_LIFE_DAYS)
    booster = lgb.train(params, lgb.Dataset(x, y, weight=weight, categorical_feature=[0, 1]), ROUNDS)
    return Model(method, train_end, booster)


def score(predicted: np.ndarray, actual: np.ndarray) -> dict:
    over = np.maximum(predicted - actual, 0)
    under = np.maximum(actual - predicted, 0)
    per_product = (over * WASTE[:, None] + under * SHORT[:, None]).sum(axis=1)
    days = actual.shape[1]
    return {
        "cost_per_week": float(per_product.sum() / days * 7),
        "error_pct": float(np.abs(predicted - actual).sum() / actual.sum() * 100),
        "waste_units_per_week": float(over.sum() / days * 7),
        "short_units_per_week": float(under.sum() / days * 7),
        "product_cost": [float(v) for v in per_product / days * 7],
    }


def backtest(world: World, method: str) -> tuple[np.ndarray, list[int]]:
    """Rolling origin: each fold trains only on days before the 14 days it forecasts."""
    first = world.days - FOLDS * HORIZON
    blocks, days = [], []
    for fold in range(FOLDS):
        start = first + fold * HORIZON
        window = range(start, start + HORIZON)
        blocks.append(train(world, method, start - 1).predict(world, window))
        days.extend(window)
    return np.hstack(blocks), days


@dataclass
class Version:
    number: int
    model: Model
    status: str
    backtest: dict | None = None
    note: str = ""


@dataclass
class Desk:
    world: World = field(default_factory=World)
    versions: list[Version] = field(default_factory=list)
    deployed: list[int] = field(default_factory=list)
    last_run: dict | None = None
    events: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        predicted, days = backtest(self.world, "seasonal")
        first = Version(1, Model("seasonal", self.world.days - 1), "Approved",
                        score(predicted, self.world.units[:, days]), "Starting rule the planners already use")
        self.versions.append(first)
        self.deployed.append(1)

    def version(self, number: int) -> Version:
        return self.versions[number - 1]

    @property
    def champion(self) -> Version:
        return self.version(self.deployed[-1])

    def run_pipeline(self, feed: str) -> dict:
        world = self.world
        steps: list[dict] = []
        run = {"feed": feed, "steps": steps, "candidates": [], "registered": None, "checks": []}
        self.last_run = run

        def step(name: str, ok: bool, detail: str) -> None:
            steps.append({"name": name, "status": "Succeeded" if ok else "Failed", "detail": detail})

        rows = export_rows(world, feed)
        run["checks"] = quality_checks(rows, world.days)
        bad = [c for c in run["checks"] if not c["passed"]]
        if bad:
            step("Data quality", False, "; ".join(f"{c['check']}: {c['found']}" for c in bad))
            run["outcome"] = "Stopped at the data checks. Nothing was trained and the endpoint is unchanged."
            self.events.append("Pipeline stopped: the export failed data checks")
            return run
        step("Data quality", True, f"{len(rows):,} rows, all checks passed")
        step("Feature engineering", True, "lags of 14, 21 and 28 days, rolling levels, weekday, season, promotion, price")

        champion = self.champion
        results = {m: backtest(world, m) for m in ("ridge", "lgbm_mean", "lgbm_quantile")}
        days = results["ridge"][1]
        unseen = [i for i, d in enumerate(days) if d > champion.model.train_end]
        if champion.model.method == "seasonal":
            keep = list(range(len(days)))
            champion_predicted = champion.model.predict(world, days)
        elif len(unseen) >= HORIZON:
            keep = unseen
            champion_predicted = champion.model.predict(world, [days[i] for i in keep])
        else:
            keep = list(range(len(days)))
            champion_predicted = backtest(world, champion.model.method)[0]
        actual = world.units[:, [days[i] for i in keep]]
        incumbent = score(champion_predicted, actual)
        for method, (predicted, _) in results.items():
            run["candidates"].append({"method": METHODS[method], "key": method, **score(predicted[:, keep], actual)})
        best = min(run["candidates"], key=lambda c: c["cost_per_week"])
        run["champion"] = {"method": METHODS[champion.model.method], "version": champion.number, **incumbent}
        run["window"] = f"{len(keep)} days, {day_date(days[keep[0]])} to {day_date(days[keep[-1]])}"
        step("Train", True, f"3 candidates, {FOLDS} training cut-offs each")
        step("Backtest", True, f"scored on {run['window']}")

        gain = 1 - best["cost_per_week"] / incumbent["cost_per_week"]
        worst = max(
            (new / old - 1, PRODUCTS[i][0])
            for i, (new, old) in enumerate(zip(best["product_cost"], incumbent["product_cost"]))
        )
        passed = gain >= MIN_IMPROVEMENT and worst[0] <= MAX_PRODUCT_WORSENING
        change = f"{abs(gain):.1%} {'cheaper' if gain >= 0 else 'dearer'} than v{champion.number} per week"
        if worst[0] > MAX_PRODUCT_WORSENING:
            change += f"; {worst[1]} is {worst[0]:.0%} worse"
        step("Release gate", passed, f"{best['method']}: {change}. Needs {MIN_IMPROVEMENT:.0%} cheaper and no "
                                     f"product more than {MAX_PRODUCT_WORSENING:.0%} worse.")
        run["best"] = best["key"]
        if not passed:
            run["outcome"] = f"Gate held. v{champion.number} stays on the endpoint and nothing was registered."
            self.events.append("Pipeline finished: no candidate beat the deployed model by enough")
            return run

        for old in self.versions:
            if old.status == "PendingManualApproval":
                old.status = "Superseded"
        number = len(self.versions) + 1
        model = train(world, best["key"], world.days - 1)
        self.versions.append(Version(number, model, "PendingManualApproval", best, change))
        run["registered"] = number
        step("Register model", True, f"v{number}, PendingManualApproval")
        run["outcome"] = f"v{number} is in the registry. A person has to approve it before it serves orders."
        self.events.append(f"v{number} registered, waiting for approval")
        return run

    def approve(self, number: int) -> None:
        if not 1 <= number <= len(self.versions) or self.version(number).status != "PendingManualApproval":
            raise ValueError("only a version waiting for approval can be approved")
        self.version(number).status = "Approved"
        self.deployed.append(number)
        self.events.append(f"v{number} approved and deployed to the endpoint")

    def rollback(self) -> None:
        if len(self.deployed) < 2:
            raise ValueError("there is no earlier version to roll back to")
        gone = self.deployed.pop()
        self.version(gone).status = "Rolled back"
        self.events.append(f"v{gone} rolled back, v{self.deployed[-1]} is serving")

    def advance(self, shifted: bool) -> None:
        added = self.world.advance(LIVE_BLOCK, shifted)
        if not added:
            raise ValueError("the sample data ends here; press Reset demo")
        self.events.append(f"{added} days of orders arrived, {'with a demand shift' if shifted else 'steady market'}")

    def monitoring(self) -> dict:
        world = self.world
        champion = self.champion
        # Only days the serving model never trained on count as evidence about it.
        start = max(champion.model.train_end + 1, world.days - 28)
        live = world.days - start
        if live <= 0:
            return {"live_days": 0, "alarm": False, "moved": []}
        window = range(start, world.days)
        now = score(champion.model.predict(world, window), world.units[:, window])
        expected = champion.backtest["cost_per_week"]
        before = world.units[:, HISTORY_DAYS - 56 : HISTORY_DAYS].mean(axis=1)
        after = world.units[:, window].mean(axis=1)
        moved = [
            {"product": PRODUCTS[i][0], "change_pct": float((after[i] / before[i] - 1) * 100)}
            for i in range(len(PRODUCTS)) if abs(after[i] / before[i] - 1) > 0.2
        ]
        earlier = None
        if len(self.deployed) > 1:
            previous = self.version(self.deployed[-2])
            earlier = {"version": previous.number,
                       "cost_per_week": score(previous.model.predict(world, window),
                                              world.units[:, window])["cost_per_week"]}
        ratio = now["cost_per_week"] / expected
        return {
            "live_days": live, "cost_per_week": now["cost_per_week"], "expected_per_week": expected,
            "error_pct": now["error_pct"], "ratio": ratio, "alarm": ratio > DRIFT_RATIO, "moved": moved,
            "previous": earlier,
        }

    def forecast(self, product: int) -> dict:
        world = self.world
        model = self.champion.model
        past = range(world.days - 56, world.days)
        ahead = range(world.days, world.days + HORIZON)
        predicted = model.predict(world, range(past.start, ahead.stop))[product]
        return {
            "product": PRODUCTS[product][0],
            "version": self.champion.number,
            "dates": [str(day_date(d)) for d in range(past.start, ahead.stop)],
            "actual": [float(world.units[product, d]) for d in past],
            "forecast": [round(float(v)) for v in predicted],
            "next_14_days_units": round(float(predicted[-HORIZON:].sum())),
        }


def pipeline_definition() -> dict:
    """The same steps written in SageMaker Pipelines' JSON shape. Images and S3 paths are left as parameters."""
    def processing(name: str, script: str, depends: list[str]) -> dict:
        return {
            "Name": name, "Type": "Processing", "DependsOn": depends,
            "Arguments": {
                "ProcessingResources": {"ClusterConfig": {
                    "InstanceType": "ml.m5.large", "InstanceCount": 1, "VolumeSizeInGB": 20}},
                "AppSpecification": {"ImageUri": {"Get": "Parameters.ImageUri"},
                                     "ContainerEntrypoint": ["python3", script]},
                "RoleArn": {"Get": "Parameters.RoleArn"},
            },
        }

    return {
        "Version": "2020-12-01",
        "Parameters": [{"Name": n, "Type": "String"} for n in ("ImageUri", "RoleArn", "OutputPath")],
        "Steps": [
            processing("DataQuality", "checks.py", []),
            processing("Features", "features.py", ["DataQuality"]),
            {"Name": "Train", "Type": "Training", "DependsOn": ["Features"], "Arguments": {
                "AlgorithmSpecification": {"TrainingImage": {"Get": "Parameters.ImageUri"},
                                           "TrainingInputMode": "File"},
                "OutputDataConfig": {"S3OutputPath": {"Get": "Parameters.OutputPath"}},
                "ResourceConfig": {"InstanceType": "ml.m5.xlarge", "InstanceCount": 1, "VolumeSizeInGB": 20},
                "StoppingCondition": {"MaxRuntimeInSeconds": 3600},
                "RoleArn": {"Get": "Parameters.RoleArn"}}},
            processing("Backtest", "backtest.py", ["Train"]),
            {"Name": "ReleaseGate", "Type": "Condition", "DependsOn": ["Backtest"], "Arguments": {
                "Conditions": [{"Type": "GreaterThanOrEqualTo",
                                "LeftValue": {"Std:JsonGet": {"PropertyFile": {"Get": "Steps.Backtest"},
                                                              "Path": "cost_saving"}},
                                "RightValue": MIN_IMPROVEMENT}],
                "IfSteps": [{"Name": "RegisterModel", "Type": "RegisterModel", "Arguments": {
                    "ModelPackageGroupName": "demand-forecast",
                    "ModelApprovalStatus": "PendingManualApproval",
                    "InferenceSpecification": {
                        "Containers": [{"Image": {"Get": "Parameters.ImageUri"}}],
                        "SupportedContentTypes": ["application/json"],
                        "SupportedResponseMIMETypes": ["application/json"]}}}],
                "ElseSteps": []}},
        ],
    }
