"""Where a job waits: one line for everybody, or one line for each district."""

import os
import sys

import redis as redis_library

from .names import NUMBERS

EVERYBODY = "everybody"
SETTINGS = ("fair", "one_line")
# Runs waiting for their turn on the server.
PENDING = "runs:pending"
ALL_QUEUES = [EVERYBODY] + [f"district-{number:02d}" for number in NUMBERS]
_client = None


def queue_for(setting, district):
    if setting == "one_line":
        return EVERYBODY
    return f"district-{district:02d}"


def redis():
    global _client
    if _client is None:
        _client = redis_library.Redis.from_url(os.environ["REDIS_URL"])
    return _client


def waiting_key(district):
    return f"waiting:{district}"


def oldest_waiting():
    """When the oldest job still in a line was queued, or None when every line is empty."""
    pipe = redis().pipeline()
    for number in NUMBERS:
        pipe.zrange(waiting_key(number), 0, 0, withscores=True)
    times = [found[0][1] for found in pipe.execute() if found]
    return min(times, default=None)


def worker_command(name):
    return [sys.executable, "-m", "celery", "--quiet", "-A", "fairturn.celery_app", "worker", "--pool=threads", "--concurrency=1",
            "-Q", ",".join(ALL_QUEUES), "-n", f"{name}@%h", "--without-gossip", "--without-mingle",
            "--without-heartbeat", "--loglevel=WARNING"]
