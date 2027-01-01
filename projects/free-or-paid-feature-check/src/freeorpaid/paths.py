import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOL = Path(os.environ.get("TOOL_DIR", ROOT / "tool"))
PAID = Path(os.environ.get("PAID_DIR", ROOT / "paid"))
DIST = Path(os.environ.get("DIST_DIR", ROOT / "dist"))
