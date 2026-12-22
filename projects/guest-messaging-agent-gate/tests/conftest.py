import os

import pytest

from guestdesk import service


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    if not os.environ.get("DATABASE_URL"):
        pytest.fail("DATABASE_URL must point at a PostgreSQL server")
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    service.reset()
