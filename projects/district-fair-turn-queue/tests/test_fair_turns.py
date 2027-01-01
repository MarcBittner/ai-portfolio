"""A real Celery worker on real Redis: who is served next, and why the prefetch limit must be 1."""

import os
import subprocess
import time

import pytest
import redis
from celery import Celery
from conftest import REDIS_URL, ROOT

# A Redis database of its own: the running system's workers must not take these jobs.
OWN_REDIS = REDIS_URL.rsplit("/", 1)[0] + "/9"


def served_order(prefetch, fair):
    """Queue 12 jobs of the big district, start one worker, then one job of a quiet district."""
    from fairturn import queues

    client = redis.Redis.from_url(OWN_REDIS)
    client.flushdb()
    sender = Celery(broker=OWN_REDIS)
    big = queues.queue_for("fair" if fair else "one_line", 1)
    quiet = queues.queue_for("fair" if fair else "one_line", 2)
    for i in range(12):
        sender.send_task("note", args=[f"big-{i}", 0.2], queue=big)
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"), FAIRTURN_PREFETCH=str(prefetch), REDIS_URL=OWN_REDIS)
    worker = subprocess.Popen(queues.worker_command("t1"), env=env, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL)
    try:
        end = time.time() + 40
        while client.llen("noted") < 1 and time.time() < end:
            time.sleep(0.02)
        sender.send_task("note", args=["quiet", 0.2], queue=quiet)
        while client.llen("noted") < 13 and time.time() < end:
            time.sleep(0.05)
        order = [item.decode() for item in client.lrange("noted", 0, -1)]
    finally:
        worker.terminate()
        worker.wait(timeout=20)
        sender.close()
        client.flushdb()
    assert len(order) == 13
    return order.index("quiet")


@pytest.fixture(autouse=True)
def _django(app_url):
    pass


def test_fair_turns_serve_the_quiet_district_next():
    assert served_order(prefetch=1, fair=True) <= 3


def test_one_line_makes_the_quiet_district_wait_for_all():
    assert served_order(prefetch=1, fair=False) == 12


def test_a_higher_prefetch_limit_destroys_the_fairness():
    assert served_order(prefetch=8, fair=True) >= 7
