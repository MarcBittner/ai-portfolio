from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from practice_api.api import create_app
from practice_api.db import DEMO_IDENTITIES

TOKENS = {handle: token for handle, _email, _role, token in DEMO_IDENTITIES}


@pytest.fixture()
def env(tmp_path):
    db_path = str(tmp_path / "practice.db")
    app = create_app(db_path, start_worker=False, seed_questions=600, seed_attempts=200)
    with TestClient(app) as client:
        yield client, db_path, app


def auth(handle: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {TOKENS[handle]}"}
