"""Generate the cohort and train once, at image build, so the service starts fast on a small instance."""

import pickle
from pathlib import Path

from . import data, measure, model, pipeline

ARTIFACT = Path(__file__).parent / "artifacts.pkl"


def build():
    tables = data.generate()
    db = pipeline.load(tables)
    rows = pipeline.features(db)
    fitted = model.train(rows)
    return {
        "tables": tables, "rows": rows, "fitted": fitted,
        "augmentation": measure.augmentation_effect(tables),
        "phenotypes": model.phenotypes(rows),
        "device_change": model.device_change(fitted),
    }


if __name__ == "__main__":
    ARTIFACT.write_bytes(pickle.dumps(build()))
