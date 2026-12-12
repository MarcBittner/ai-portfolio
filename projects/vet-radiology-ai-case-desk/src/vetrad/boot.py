"""Migrate and load the sample studies before the server starts."""
import os

import django
from django.core.management import call_command


def main() -> None:
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "vetrad.settings")
    django.setup()
    call_command("migrate", verbosity=0)
    from vetrad.service import seed

    seed()


if __name__ == "__main__":
    main()
