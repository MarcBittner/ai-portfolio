from django.core.management.base import BaseCommand

from datakit.seed import reset


class Command(BaseCommand):
    def handle(self, *args, **options):
        reset()
