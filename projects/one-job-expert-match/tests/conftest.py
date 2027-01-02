import json
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent


@pytest.fixture(scope="session")
def truth():
    return json.loads((ROOT / "data" / "truth.json").read_text())
