import os

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "legalplan.settings")

import django

django.setup()

import threading  # noqa: E402
from datetime import date as real_date  # noqa: E402

import pytest  # noqa: E402

from connector import app as connector_app  # noqa: E402
from legalplan import service  # noqa: E402


@pytest.fixture(scope="session")
def connector_server():
    server = connector_app.create_server("127.0.0.1", 0)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{port}"
    server.shutdown()
    server.server_close()


@pytest.fixture(autouse=True)
def connector_url(settings, connector_server):
    settings.CONNECTOR_URL = connector_server
    settings.LLM_GATEWAY_URL = ""
    return connector_server


@pytest.fixture(autouse=True)
def fixed_today(monkeypatch):
    class Today(real_date):
        @classmethod
        def today(cls):
            return cls(2026, 12, 20)

    monkeypatch.setattr(service, "date", Today)


@pytest.fixture
def seeded(db):
    from legalplan.seed import seed_all

    seed_all()
    return None


@pytest.fixture
def client():
    from rest_framework.test import APIClient

    return APIClient()
