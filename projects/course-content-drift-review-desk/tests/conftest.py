import pytest

from desk.seed import seed


@pytest.fixture(autouse=True)
def eager(settings):
    settings.DESK_EAGER = True
    settings.WHITENOISE_ROOT = None


@pytest.fixture
def seeded(db):
    seed()
