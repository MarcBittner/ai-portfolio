import json
from pathlib import Path

SET = json.loads((Path(__file__).resolve().parents[1] / "src/studyhelper/data/testset.json").read_text())
