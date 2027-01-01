import pytest

from pumppick.train import build


@pytest.fixture(scope="session")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("artifacts")
    build(out)
    return out
