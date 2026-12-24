import pytest

from cutover.main import ORDER, SAMPLE


@pytest.fixture
def files() -> dict[str, str]:
    return {n: (SAMPLE / n).read_text() for n in ORDER}
