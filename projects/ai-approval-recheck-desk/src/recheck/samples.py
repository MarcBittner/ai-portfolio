from pathlib import Path

import yaml

ORDER = ["returns", "outfits", "points", "applicants", "demand", "copywriter", "storesearch"]
SAMPLES = {k: yaml.safe_load((Path(__file__).parent / "sample" / f"{k}.yaml").read_text("utf8")) for k in ORDER}
