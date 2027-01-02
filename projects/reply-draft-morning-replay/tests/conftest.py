import json
from pathlib import Path

import pytest

DATA = Path(__file__).resolve().parents[1] / "src" / "draftmorning" / "data"


def load(name):
    return json.loads((DATA / name).read_text())


@pytest.fixture(scope="session")
def pages():
    return load("pages.json")
