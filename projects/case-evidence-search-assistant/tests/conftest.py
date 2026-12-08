import pytest

from casefile.index import CaseIndex


@pytest.fixture(scope="session")
def idx():
    return CaseIndex()
