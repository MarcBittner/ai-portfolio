import pytest
import redis
from django.conf import settings
from django.core.management import call_command
from django.db import connection
from rest_framework.test import APIClient

from dcim.management.commands.seed import seed


@pytest.fixture(scope="session")
def django_db_setup(django_db_setup, django_db_blocker):
    with django_db_blocker.unblock():
        seed(extra_addresses=20000)
        with connection.cursor() as cur:
            cur.execute("ANALYZE")
    yield
    with django_db_blocker.unblock():
        call_command("flush", interactive=False)


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def queue_conn():
    conn = redis.Redis.from_url(settings.REDIS_URL)
    conn.flushdb()
    yield conn
    conn.flushdb()
