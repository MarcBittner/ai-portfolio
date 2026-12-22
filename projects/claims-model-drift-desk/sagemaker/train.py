"""SageMaker script-mode training entry point. Reads SM_CHANNEL_TRAIN/claims.json, writes SM_MODEL_DIR."""
import json
import os
from pathlib import Path

import joblib

from claimdrift.model import evaluate, train


def main() -> None:
    rows = json.loads((Path(os.environ["SM_CHANNEL_TRAIN"]) / "claims.json").read_text())
    cut = len(rows) * 3 // 4
    model = train(rows[:cut])
    out = Path(os.environ["SM_MODEL_DIR"])
    joblib.dump(model, out / "model.joblib")
    (out / "metrics.json").write_text(json.dumps(evaluate(model, rows[cut:])))


if __name__ == "__main__":
    main()
