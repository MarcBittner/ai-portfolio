"""Train the line model and run the benchmark: python -m docqa.build <dir>."""

import json
import sys
from pathlib import Path

import numpy as np

from .bench import run
from .roles import train


def main(out: str) -> None:
    target = Path(out)
    target.mkdir(parents=True, exist_ok=True)
    net = train()
    np.savez(target / "roles.npz", **net)
    result = run(net)
    (target / "bench.json").write_text(json.dumps(result))
    for name, part in result.items():
        print(name, json.dumps({k: part[k] for k in ("kinds", "line_roles", "grounded")}))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "artifacts")
