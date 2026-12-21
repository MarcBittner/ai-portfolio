import pytest


@pytest.fixture(autouse=True)
def _no_gateway(monkeypatch):
    """Tests never reach the network: the deterministic template path is the default."""
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
