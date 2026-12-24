import os

import django
from django.core.management import call_command

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "caregap.settings")
django.setup()

from caregap.seed import seed  # noqa: E402

call_command("migrate", verbosity=0, interactive=False)
seed()
