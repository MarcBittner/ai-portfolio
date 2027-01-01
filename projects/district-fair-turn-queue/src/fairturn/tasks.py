"""The confirmation job: read the pupil's record, write the confirmation, send the text."""

import os
import time

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "fairturn.settings")
django.setup()

from django.db import DatabaseError, close_old_connections
from django.db.models import DateTimeField, Func

from .celery_app import app
from .db import district_tx
from .models import Application, Confirmation
from .names import district as district_name
from .queues import redis, waiting_key

# Stands in for a text message service, which this demo does not call.
TEXT_SERVICE_SECONDS = 0.15


class NotThisDistrict(Exception):
    pass


def _report(probe, words):
    if probe:
        redis().set(probe, words, ex=600)


@app.task(name="confirm", bind=True, max_retries=0)
def confirm(self, application_id, district, run, schema="guarded", probe=None):
    close_old_connections()
    if district is not None:
        redis().zrem(waiting_key(district), application_id)
    try:
        with district_tx(district, schema):
            application = Application.objects.select_related("pupil").filter(id=application_id, run_id=run).first()
            if application is None:
                raise NotThisDistrict(f"no such application in {district_name(district)}")
            Application.objects.filter(id=application_id, started_at=None).update(started_at=_clock())
    except (NotThisDistrict, DatabaseError) as error:
        _report(probe, "refused: " + str(error).splitlines()[0])
        raise
    time.sleep(TEXT_SERVICE_SECONDS)
    message = f"{application.pupil.full_name}: application to {application.school} received."
    with district_tx(district, schema):
        Confirmation.objects.bulk_create(
            [Confirmation(run_id=run, district_id=application.district_id, application_id=application_id,
                          message=message)],
            ignore_conflicts=True,
        )
        Application.objects.filter(id=application_id, confirmed_at=None).update(confirmed_at=_clock())
    _report(probe, "confirmed")


def _clock():
    return Func(function="clock_timestamp", output_field=DateTimeField())
