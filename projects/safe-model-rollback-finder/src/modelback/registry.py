"""Train each version and register it in a real MLflow registry, in the library of its own time.

Run as `python -m modelback.registry WORKDIR FIRST LAST`. Versions must be registered in order.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

os.environ.setdefault("MLFLOW_DISABLE_TELEMETRY", "true")
os.environ.setdefault("DO_NOT_TRACK", "true")
os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")

import cloudpickle
import mlflow
import mlflow.sklearn
import numpy as np
import sklearn
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from . import features, world

NAME = "readmission-risk"


def connect(workdir: Path) -> mlflow.MlflowClient:
    mlflow.set_tracking_uri(f"sqlite:///{workdir.resolve()}/registry.db")
    mlflow.set_registry_uri(f"sqlite:///{workdir.resolve()}/registry.db")
    return mlflow.MlflowClient()


def file_fingerprint(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def model_file(model_dir: Path) -> Path:
    return next(p for p in (model_dir / "model.pkl", model_dir / "model.cloudpickle") if p.exists())


def example_rows(version: int, size: int = world.EXAMPLES) -> np.ndarray:
    """Which discharges a version stored at release. A larger set starts with the smaller one."""
    return np.random.default_rng(900 + version).permutation(world.YEAR_SIZE)[:size]


def fit(version: int, strength: float = 1.0):
    date, release, _ = world.VERSIONS[version]
    image = world.image_for(version, date, sklearn.__version__)
    source = world.discharges(6000, seed=100 + version)
    inputs = features.build(release, world.feed(source, world.changes_on(date)), image)
    model = make_pipeline(StandardScaler(), LogisticRegression(C=strength, max_iter=1000))
    model.fit(inputs, world.returned(source, seed=500 + version))
    return model, inputs


def register(workdir: Path, version: int) -> None:
    client = connect(workdir)
    experiment = client.get_experiment_by_name("releases")
    experiment_id = experiment.experiment_id if experiment else client.create_experiment(
        "releases", artifact_location=(workdir.resolve() / "artifacts").as_uri()
    )
    date, release, months = world.VERSIONS[version]
    model, inputs = fit(version)
    year = world.discharges()
    image = world.image_for(version, date, sklearn.__version__)
    _, _, then = world.original_pieces(version, sklearn.__version__)
    year_inputs = features.build(release, world.feed(year, then), image)
    risks = model.predict_proba(year_inputs)[:, 1]
    (workdir / "truth").mkdir(exist_ok=True)
    np.save(workdir / "truth" / f"v{version}.npy", risks)

    rows = example_rows(version)
    stored = {"records": json.loads(year.iloc[rows].to_json(orient="records", double_precision=10)),
              "risk": risks[rows].tolist()}
    with mlflow.start_run(experiment_id=experiment_id, run_name=f"release-{version}") as run:
        info = mlflow.sklearn.log_model(
            model,
            name="model",
            serialization_format="cloudpickle",
            pyfunc_predict_fn="predict_proba",
            signature=mlflow.models.infer_signature(inputs.head(), model.predict_proba(inputs.head())),
            registered_model_name=NAME,
        )
        mlflow.log_dict(stored, "stored_examples.json")
    made = str(info.registered_model_version)
    if made != str(version):
        raise RuntimeError(f"registry gave version {made}, expected {version}")
    local = Path(mlflow.artifacts.download_artifacts(f"models:/{NAME}/{version}"))
    tags = {
        "released": date,
        "feature_code": release,
        "image": f"release-{version}",
        "library": sklearn.__version__,
        "model_sha256": file_fingerprint(model_file(local)),
        "approved_by": world.APPROVER,
        "approved_on": date,
        "approval_until": world.add_months(date, months),
        "stored_examples_run": run.info.run_id,
    }
    for key, value in tags.items():
        client.set_model_version_tag(NAME, str(version), key, value)
    if version == world.LIVE:
        client.set_registered_model_alias(NAME, "champion", str(version))

def model_dir(workdir: Path, night: str, version: int) -> Path:
    """Where tonight's copy of a model file lies. On some nights a file in storage was replaced."""
    kind = world.NIGHTS[night]["files"].get(version)
    if kind:
        return workdir / "replaced" / f"{kind}-v{version}"
    connect(workdir)
    return Path(mlflow.artifacts.download_artifacts(f"models:/{NAME}/{version}"))


def replace_files(workdir: Path) -> None:
    """Made-up storage accidents: the same model saved again, or another fit saved over it."""
    for night in world.NIGHTS.values():
        for version, kind in night["files"].items():
            target = workdir / "replaced" / f"{kind}-v{version}"
            if target.exists():
                continue
            connect(workdir)
            original = Path(mlflow.artifacts.download_artifacts(f"models:/{NAME}/{version}"))
            shutil.copytree(original, target)
            path = model_file(target)
            if kind == "resaved":
                with path.open("rb") as handle:
                    model = cloudpickle.load(handle)
                protocol = 4
            else:
                model, protocol = fit(version, strength=0.05)[0], 5
            with path.open("wb") as handle:
                cloudpickle.dump(model, handle, protocol=protocol)


if __name__ == "__main__":
    target = Path(sys.argv[1])
    target.mkdir(parents=True, exist_ok=True)
    for number in range(int(sys.argv[2]), int(sys.argv[3]) + 1):
        register(target, number)
        print(f"registered version {number} with scikit-learn {sklearn.__version__}", flush=True)
