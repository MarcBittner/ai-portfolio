import pytest

from enginegate import data, main


@pytest.fixture(scope="session")
def sample() -> data.Test:
    return data.read(main.SAMPLE.read_text())
