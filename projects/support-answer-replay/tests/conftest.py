import pytest

from answer_replay.service import Service


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("MODEL_GATEWAY_URL", raising=False)


@pytest.fixture
def service(tmp_path):
    s = Service(tmp_path)
    yield s
    s.close()
