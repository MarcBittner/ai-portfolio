import os
from pathlib import Path

ROOT = Path(os.environ.get("RELEASECHECK_ROOT") or Path(__file__).resolve().parents[2])
DATA = ROOT / "data"
LOGS = ROOT / "logs"
