import asyncio

import pytest

from dayonegate import data
from dayonegate.run import prepare


@pytest.fixture(autouse=True)
def no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


@pytest.fixture
def run_sample():
    def go(sample_id, message=None, directory=None, **hire_changes):
        sample = data.sample(sample_id)
        hire = {**sample["hire"], **hire_changes}
        return asyncio.run(
            prepare(hire, sample["sender"], message or sample["message"], directory))

    return go
