import json
from pathlib import Path

GUIDE = json.loads((Path(__file__).parent / "static" / "guide.json").read_text())
GUIDE_QUESTIONS = [g["q"] for g in GUIDE]
