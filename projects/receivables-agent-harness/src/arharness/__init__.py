import sys
from pathlib import Path

_vendor = Path(__file__).resolve().parents[2] / "vendor"
if _vendor.is_dir():
    sys.path.append(str(_vendor))
