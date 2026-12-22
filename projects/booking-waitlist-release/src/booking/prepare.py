"""Migrate and load the sample data; run once before the server starts."""

import os

import django
from django.core.management import call_command

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "booking.settings")
django.setup()

from booking import seed  # noqa: E402

call_command("migrate", verbosity=0)
seed.reset()
