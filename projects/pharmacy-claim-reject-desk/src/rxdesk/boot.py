"""Migrate and load the sample claims before the server starts."""
import os

import django
from django.core.management import call_command


def main() -> None:
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "rxdesk.settings")
    django.setup()
    call_command("migrate", verbosity=0)
    from rxdesk.service import seed

    seed()


if __name__ == "__main__":
    main()
