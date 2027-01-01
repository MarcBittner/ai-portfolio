import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from app.school import make  # noqa: E402

for seed in (3, 4, 5, 6, 7):
    (Path(__file__).parent.parent / "app" / "schools" / f"school-{seed}.json").write_text(json.dumps(make(seed), separators=(",", ":")) + "\n")
