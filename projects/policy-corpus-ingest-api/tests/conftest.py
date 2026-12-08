import os
import tempfile

os.environ["DJANGO_SETTINGS_MODULE"] = "policyflow.settings"
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "t.sqlite3")

import django  # noqa: E402

django.setup()

import pytest  # noqa: E402
from django.test import Client  # noqa: E402

from policyflow import store  # noqa: E402

store.init_db()


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    store.reset()


@pytest.fixture
def client():
    return Client()
