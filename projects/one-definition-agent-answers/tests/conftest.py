import pytest

from oneanswer.lake import Lake


@pytest.fixture(scope="session")
def lake(tmp_path_factory):
    return Lake.build(tmp_path_factory.mktemp("lake"))
