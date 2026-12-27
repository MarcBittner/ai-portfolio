"""The invented pilot the page opens with."""
from pathlib import Path

SAMPLE = {p.stem: p.read_text("utf8") for p in sorted(Path(__file__).parent.glob("*.csv"))}
SAMPLE_SETTINGS = {"client": "Freight insurer", "bar": 0.92, "person_hour": 38, "credit": 25000, "draft_design": "Tool-using agent"}
