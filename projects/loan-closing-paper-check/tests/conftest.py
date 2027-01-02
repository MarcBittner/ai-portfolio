import json
from pathlib import Path

import pytest

from closingcheck import folder

KEY = json.loads((Path(__file__).parent / "answer_key.json").read_text())


@pytest.fixture
def shown():
    return folder.load(folder.SHOWN)
