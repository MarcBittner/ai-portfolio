import pytest

from paymove.check import Env


@pytest.fixture(scope="session")
def env(tmp_path_factory):
    env = Env(tmp_path_factory.mktemp("paymove"))
    yield env
    env.close()
