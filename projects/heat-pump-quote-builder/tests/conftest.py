import os

import django
import pytest

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "heatquote.settings")
os.environ.pop("LLM_GATEWAY_URL", None)


@pytest.fixture(scope="session", autouse=True)
def database(tmp_path_factory):
    os.environ["DB_PATH"] = str(tmp_path_factory.mktemp("db") / "test.db")
    django.setup()
    from django.core.management import call_command

    call_command("migrate", verbosity=0)
