import pytest

from agent_sandbox.agent import Runtime
from agent_sandbox.data import build_tenant


@pytest.fixture()
def rt():
    return Runtime()


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


@pytest.fixture()
def vins():
    a, b = build_tenant("101"), build_tenant("102")
    return a["vehicles"][0]["vin"], b["vehicles"][0]["vin"]
