"""What is really true of a case: score the whole made-up year with the pieces that would go back and
compare with what the original pieces scored. Nothing here is shown to the checker."""

from __future__ import annotations

from functools import cache
from pathlib import Path

import numpy as np

from . import features, world
from .registry import model_dir

import mlflow  # isort: skip

KEPT_IMAGES = 10  # fixed here on its own; the checker reads the Terraform file


@cache
def _year():
    return world.discharges()


@cache
def _table(changes: frozenset[str]):
    return world.feed(_year(), changes)


@cache
def _model(path: str):
    return mlflow.pyfunc.load_model(path)


def original(workdir: Path, version: int) -> np.ndarray:
    return np.load(Path(workdir) / "truth" / f"v{version}.npy")


def wrong(workdir: Path, night: str, way: str, version: int) -> int | None:
    """Discharges of the year that would get another risk. None when the pieces cannot be run."""
    import sklearn

    date = world.NIGHTS[night]["date"]
    if way == "model_code_image":
        pushed = sorted((d, tag) for d, tag in world.IMAGE_PUSHES if d <= date)
        if f"release-{version}" not in {tag for _, tag in pushed[-KEPT_IMAGES:]}:
            return None
    release, image = world.pieces(way, version, night, sklearn.__version__)
    model = _model(str(model_dir(Path(workdir), night, version)))
    try:
        risks = model.predict(features.build(release, _table(world.changes_on(date)), image))[:, 1]
    except (KeyError, mlflow.exceptions.MlflowException):
        return None
    return int((np.abs(risks - original(workdir, version)) > world.TOLERANCE).sum())
