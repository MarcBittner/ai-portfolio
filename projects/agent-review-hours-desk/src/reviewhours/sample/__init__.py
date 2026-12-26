"""The invented week the page opens with."""
from pathlib import Path

SAMPLE = {p.stem: p.read_text("utf8") for p in sorted(Path(__file__).parent.glob("*.csv"))}
SAMPLE_SETTINGS = {"today": "2027-01-11", "version": "4", "next_version": "5", "limit": 0.4}
