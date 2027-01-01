"""Takes one waiting run at a time, plays the morning against the web, and counts it."""

import json
import logging
import os
import threading
import time
from datetime import timedelta

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "fairturn.settings")
django.setup()

from django.db import close_old_connections, connection
from django.utils import timezone

from . import results, rush, ways
from .access import district_key
from .cleanup import forget
from .db import district_tx
from .models import Application, Pupil, Run
from .names import BIG, FIRST, LAST, NUMBERS
from .queues import ALL_QUEUES, PENDING, redis, waiting_key

log = logging.getLogger("conductor")
KEEP = timedelta(hours=1)


def seed_pupils(run):
    for number in NUMBERS:
        count = rush.PUPILS_BIG if number == BIG else rush.PUPILS_OTHER
        with district_tx(number):
            Pupil.objects.bulk_create([
                Pupil(run_id=run, district_id=number, pupil_number=rush.pupil_number(number, i),
                      full_name=f"{FIRST[(i + number) % len(FIRST)]} {LAST[(i * 5 + number) % len(LAST)]}",
                      grade=1 + i % 8)
                for i in range(count)
            ])


def wait_for(condition, deadline, what, every=0.1):
    while not condition():
        if time.time() > deadline:
            raise TimeoutError(what)
        time.sleep(every)


def confirmed(run):
    total = 0
    for number in NUMBERS:
        with district_tx(number):
            total += Application.objects.filter(run_id=run, confirmed_at__isnull=False).count()
    return total


def execute(run, port):
    # A third worker left from the last run would give this one a head start.
    wait_for(lambda: not redis().exists("scale:running"), time.time() + 30, "the third worker did not stop")
    # Nothing of an earlier run that failed may still wait in a line.
    redis().delete("scale:events", *ALL_QUEUES, *[waiting_key(n) for n in NUMBERS])
    seed_pupils(run.id)
    sends = rush.plan()
    keys = {n: district_key(n, run.id, run.setting) for n in NUMBERS}
    started = time.time()
    deadline = started + rush.RUN_LIMIT_SECONDS
    found = {}

    def check():
        try:
            time.sleep(rush.QUIET_LEAD_SECONDS + 1)
            found["ways"] = ways.try_all(run.id, run.setting, port, deadline)
        except Exception as error:  # noqa: BLE001 - reported by the run, which then fails
            found["error"] = error
        finally:
            connection.close()

    checker = threading.Thread(target=check)
    checker.start()
    sent = rush.play(sends, port, keys, started)
    if sent["failed"]:
        raise RuntimeError(sent["failed"][0])
    wait_for(lambda: confirmed(run.id) >= len(sent["first_sent"]), deadline, "confirmations did not finish in time",
             every=0.5)
    checker.join()
    if "error" in found:
        raise found["error"]
    wait_for(lambda: not redis().exists("scale:running"), time.time() + 30, "the third worker did not stop")
    events = [json.loads(e) for e in redis().lrange("scale:events", 0, -1)]
    result = results.build(run.id, run.setting, started, sends, sent, events)
    result["ways"] = found["ways"]
    result["run_seconds"] = round(time.time() - started, 1)
    return result


def sweep():
    """Rows older than an hour go."""
    old = list(Run.objects.filter(created_at__lt=timezone.now() - KEEP).values_list("id", flat=True))
    for run in old:
        forget(run)


def main():
    logging.basicConfig(level=logging.WARNING)
    port = int(os.environ.get("PORT", "8080"))
    swept = 0.0
    while True:
        close_old_connections()
        if time.time() - swept > 300:
            sweep()
            swept = time.time()
        item = redis().brpop(PENDING, timeout=2)
        if not item:
            continue
        run = Run.objects.filter(id=int(item[1])).first()
        if run is None:
            continue
        redis().set("runs:now", run.id, ex=rush.RUN_LIMIT_SECONDS * 2)
        Run.objects.filter(id=run.id).update(status="running")
        try:
            Run.objects.filter(id=run.id).update(result=execute(run, port), status="done")
        except Exception:
            log.exception("run failed")
            Run.objects.filter(id=run.id).update(status="failed")
        finally:
            # The copy without protection never outlives its run.
            ways.forget_copy(run.id)
        redis().delete("runs:now")


if __name__ == "__main__":
    main()
