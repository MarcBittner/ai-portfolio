import os

import pytest

from alertdesk import db


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    if not os.environ.get("DATABASE_URL"):
        pytest.skip("needs DATABASE_URL")
    db.reset()
