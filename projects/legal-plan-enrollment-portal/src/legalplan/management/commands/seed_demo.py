from django.core.management.base import BaseCommand

from legalplan.seed import seed_all


class Command(BaseCommand):
    help = "Restore the synthetic sample plans, members and sample matter."

    def handle(self, *args, **options):
        seed_all()
        self.stdout.write("seeded sample data")
