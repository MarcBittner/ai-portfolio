"""Writes src/refusalreport/data/coverage.json. Run from the project folder: python3 scripts/coverage_count.py"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
from refusalreport import coverage  # noqa: E402

out = {"per_rate": coverage.PER_RATE, "runs": coverage.PER_RATE * len(coverage.RATES),
       "usual": coverage.count(0.7), "never_together": coverage.count(0.0), "always_together": coverage.count(1.0),
       "five_situations": coverage.count(0.7, situations=5)}
(Path(coverage.__file__).parent / "data" / "coverage.json").write_text(json.dumps(out, indent=1) + "\n")
print(json.dumps(out, indent=1))
