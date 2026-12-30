import os
import sys
from pathlib import Path

VENDOR = Path(__file__).resolve().parents[2] / "vendor"
if VENDOR.is_dir():
    sys.path.insert(0, str(VENDOR))


def setup():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "screendesk.settings")
    import django

    django.setup()
    from django.db import connection

    from .models import Applicant, Event, Job
    from .seed import seed

    have = connection.introspection.table_names()
    with connection.schema_editor() as editor:
        for model in (Applicant, Event, Job):
            if model._meta.db_table not in have:
                editor.create_model(model)
    seed()
