import os

import django


def main() -> None:
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "drift_desk.settings")
    django.setup()
    from django.core.management import call_command

    from .seed import seed

    call_command("migrate", run_syncdb=True, verbosity=0)
    seed()


if __name__ == "__main__":
    main()
