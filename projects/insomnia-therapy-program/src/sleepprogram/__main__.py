"""Migrate, load the sample data into an empty database, then serve."""

import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "sleepprogram.settings")
django.setup()

from django.core.management import call_command  # noqa: E402
from django.db import connections  # noqa: E402

from sleepprogram.program import seed  # noqa: E402
from sleepprogram.program.models import Patient  # noqa: E402

call_command("migrate", verbosity=0)
if not Patient.objects.exists():
    seed.reset()
connections.close_all()
os.execvp("gunicorn", ["gunicorn", "sleepprogram.wsgi", "--bind", f"0.0.0.0:{os.environ.get('PORT', '8080')}",
                       "--workers", "1", "--threads", "4", "--access-logfile", "-"])
