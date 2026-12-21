from django.core.management.base import BaseCommand

from cycle_desk.ledger.seed import seed


class Command(BaseCommand):
    help = "Load the fictional customers, plans and November meter reads"

    def handle(self, *args, **opts):
        seed()
