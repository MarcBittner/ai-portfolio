from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"
SETS = sorted(p.name for p in DATA.iterdir() if p.is_dir())
