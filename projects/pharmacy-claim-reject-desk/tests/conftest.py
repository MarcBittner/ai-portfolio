import os
import tempfile

import django
import pytest

if "DATABASE_URL" not in os.environ:
    os.environ["DATABASE_URL"] = "sqlite:///" + tempfile.mkdtemp() + "/test.sqlite3"
os.environ.pop("LLM_GATEWAY_URL", None)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "rxdesk.settings")
django.setup()


@pytest.fixture()
def seeded():
    from rxdesk import boot

    boot.main()
