import pytest

from cardscope.records import load


@pytest.fixture
def firm():
    return load("main")
