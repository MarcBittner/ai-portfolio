import json
from pathlib import Path

FILES = ("directory", "registration", "policies", "signins")


def load() -> dict:
    folder = Path(__file__).parent / "data"
    return {name: json.loads((folder / f"{name}.json").read_text()) for name in FILES}
