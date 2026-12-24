import json
from pathlib import Path

HERE = Path(__file__).parent


def load(*names):
    """The sample plans by workspace name, and the site file."""
    return {n: json.loads((HERE / f"{n}.json").read_text()) for n in names or ("aws", "azure")}, (HERE / "site.yaml").read_text()
