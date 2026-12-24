import pytest

from filerdesk import samples
from filerdesk.desk import Desk

ROOM = "r" * 16


@pytest.fixture
def desk(tmp_path, monkeypatch):
    """Harbor Point is FA-1001 and ready. The other samples are in the order of samples.applications."""
    d = Desk(tmp_path / "t.db")
    d.enter(ROOM)
    return d


@pytest.fixture
def statement():
    return samples.statement
