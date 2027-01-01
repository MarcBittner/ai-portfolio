import pytest


@pytest.fixture(autouse=True)
def no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    monkeypatch.delenv("PERMIT_LIVE_MODEL", raising=False)
