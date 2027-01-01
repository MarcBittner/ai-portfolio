import pytest

from rescuedesk import sample as sample_module


@pytest.fixture
def sample():
    return sample_module.load()
