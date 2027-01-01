import pytest

from factsheet.store import Store


@pytest.fixture
def store(tmp_path):
    return Store.build(tmp_path / "sheet.db")
