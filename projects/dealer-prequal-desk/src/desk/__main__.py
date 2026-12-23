"""Create the tables and sample data: python -m desk"""
import os

import django
from django.core.management import call_command

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "desk.settings")
django.setup()

from desk.seed import seed_if_empty  # noqa: E402

call_command("migrate", verbosity=0)
seed_if_empty()
