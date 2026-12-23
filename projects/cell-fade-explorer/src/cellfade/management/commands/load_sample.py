from django.core.management.base import BaseCommand

from cellfade.seed import load


class Command(BaseCommand):
    def handle(self, *args, **options):
        load()
