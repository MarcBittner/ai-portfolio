import pytest

from faultdesk import sample_files


@pytest.fixture
def files():
    return sample_files()
