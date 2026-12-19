import os
import tempfile

import pytest
from fastapi.testclient import TestClient

from practice_desk import api


@pytest.fixture(scope="session")
def client():
    root = tempfile.mkdtemp(prefix="practice-desk-test-")
    os.environ["PGROOT"] = root
    os.environ.pop("LLM_GATEWAY_URL", None)
    with TestClient(api.app) as c:
        yield c


@pytest.fixture()
def fresh(client):
    assert client.post("/api/reset").status_code == 200
    return client


def sign_session(c, aid: int, ack: bool = True) -> int:
    d = c.post(f"/api/appointments/{aid}/draft", json={"use_model": False}).json()
    r = c.post(f"/api/notes/{d['note_id']}/sign", json={"ack_risk": ack})
    assert r.status_code == 200, r.text
    return d["note_id"]
