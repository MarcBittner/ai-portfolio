"""Celery on Redis. Workers take from the lines in turn and hold one job at a time."""

import json
import os
import time

from celery import Celery
from celery.signals import worker_ready

from .queues import redis

app = Celery("fairturn", broker=os.environ.get("REDIS_URL"), include=["fairturn.tasks"])
app.conf.update(
    task_acks_late=True,
    # A higher limit lets a worker set aside a handful of one district's jobs, ahead of the turn.
    worker_prefetch_multiplier=int(os.environ.get("FAIRTURN_PREFETCH", "1")),
    broker_transport_options={"queue_order_strategy": "round_robin"},
    task_ignore_result=True,
    broker_connection_retry_on_startup=True,
    worker_hijack_root_logger=False,
)


@app.task(name="note")
def note(label, seconds):
    """A job that only records its turn, so a test can watch the order a real worker serves."""
    time.sleep(seconds)
    redis().rpush("noted", label)


@worker_ready.connect
def _ready(sender=None, **_):
    if str(getattr(sender, "hostname", "")).startswith("extra@"):
        redis().rpush("scale:events", json.dumps({"what": "working", "at": time.time()}))
