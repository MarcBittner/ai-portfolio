import json
from pathlib import Path

SAMPLES = json.loads((Path(__file__).parent / "samples.json").read_text(encoding="utf-8"))
