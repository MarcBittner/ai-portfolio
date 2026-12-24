import copy

import pytest

from answercheck.model import Scenario
from answercheck.samples import SAMPLES


@pytest.fixture
def weekend_raw():
    return copy.deepcopy(SAMPLES[0]["scenario"])


@pytest.fixture
def weekend(weekend_raw):
    return Scenario.model_validate(weekend_raw)


@pytest.fixture
def night():
    return Scenario.model_validate(copy.deepcopy(SAMPLES[1]["scenario"]))


@pytest.fixture
def answers():
    return {a["name"][-1]: a["text"] for a in SAMPLES[0]["answers"]}
