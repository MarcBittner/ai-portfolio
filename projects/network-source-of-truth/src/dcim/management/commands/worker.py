import redis
from django.conf import settings
from django.core.management.base import BaseCommand
from rq import Worker

from dcim import jobs


class Command(BaseCommand):
    def handle(self, *args, **options):
        Worker([jobs.QUEUE], connection=redis.Redis.from_url(settings.REDIS_URL)).work(with_scheduler=True)
