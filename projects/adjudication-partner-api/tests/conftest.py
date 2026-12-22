import pytest
from django.test import Client
from werkzeug.test import Client as WsgiClient

from partner_api.app import create_app
from platform_core import migration


@pytest.fixture
def seeded(db):
    migration.ensure_views()
    migration.seed()


@pytest.fixture
def migrated(seeded):
    for _ in range(3):
        migration.backfill()


@pytest.fixture
def core():
    return Client()


@pytest.fixture
def partner():
    return WsgiClient(create_app())
