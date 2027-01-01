import pytest
from score import book_of

from nextstep.desk import Desk


@pytest.fixture(scope="session")
def desk():
    return Desk()


@pytest.fixture(scope="session")
def set_a():
    return book_of("a")
