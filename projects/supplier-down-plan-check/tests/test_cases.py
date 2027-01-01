import pytest
from fastapi.testclient import TestClient

from downcheck.api import app
from downcheck.cases import CASES, check

client = TestClient(app)


def test_there_are_thirty_cases():
    assert len(CASES) == 30


@pytest.mark.parametrize("case", CASES, ids=[c["title"] for c in CASES])
def test_case_gives_the_answer_written_for_it(case):
    assert check(case) == []
