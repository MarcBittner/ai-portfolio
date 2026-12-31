from pathlib import Path

import pytest

from gate.history import History
from gate.incidents import SUITE

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def history(tmp_path_factory):
    return History(ROOT / "history" / "shop.bundle", tmp_path_factory.mktemp("work"), {i.tag for i in SUITE})


def diff(key):
    return (ROOT / "changes" / key / "change.diff").read_text()
