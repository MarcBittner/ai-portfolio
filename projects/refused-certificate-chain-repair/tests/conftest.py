import pytest

from certrepair.make_sets import make_sets


@pytest.fixture(scope="session")
def sets_dir(tmp_path_factory):
    out = tmp_path_factory.mktemp("sets")
    make_sets(out)
    return out
