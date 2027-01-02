import anyio
import pytest

from promisecheck import usual_tests
from promisecheck.gateway import open_platform
from promisecheck.settings import TODAY


def test_there_are_24():
    assert len(usual_tests.TESTS) == 24


@pytest.mark.parametrize("case", usual_tests.TESTS, ids=lambda f: f.__name__)
def test_usual(case):
    async def go():
        async with open_platform(TODAY) as p:
            await case(p)

    anyio.run(go)
