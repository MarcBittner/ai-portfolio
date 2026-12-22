from functools import lru_cache
from pathlib import Path

import yaml

SPEC_PATH = Path(__file__).parent / "slo" / "account-access.yaml"


@lru_cache
def load() -> dict:
    spec = yaml.safe_load(SPEC_PATH.read_text())
    for o in spec["objectives"]:
        if not 0 < o["target"] < 100:
            raise ValueError(f"{o['id']}: target must be between 0 and 100")
    return spec
