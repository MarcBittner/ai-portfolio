"""Writes observability/rules.yaml and dashboard.json from the promises in domain.py."""

import json
from pathlib import Path

from readslo import observability

OUT = Path(__file__).resolve().parents[1] / "observability"
(OUT / "rules.yaml").write_text(observability.rules())
(OUT / "dashboard.json").write_text(json.dumps(observability.dashboard(), indent=2) + "\n")
