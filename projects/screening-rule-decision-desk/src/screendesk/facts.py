"""Reading applications out of the database: the slow way, the fast way and the cached way."""
import time

from django.core.cache import cache
from django.db import connection
from django.test.utils import CaptureQueriesContext

from .models import Applicant

KEY = "facts:v1"


def _fact(a, events, jobs):
    return {
        "ref": a.ref,
        "licence_class": a.licence_class,
        "years_licensed": a.years_licensed,
        "failed_drug_test": a.failed_drug_test,
        "events": [(e.kind, e.months_ago) for e in events],
        "jobs": [(j.started_months_ago, j.ended_months_ago) for j in jobs],
    }


def load_one_by_one():
    # .filter() on the related manager sends one query per applicant per table.
    return [_fact(a, a.events.filter(), a.jobs.filter()) for a in Applicant.objects.all()]


def load_prefetched():
    qs = Applicant.objects.prefetch_related("events", "jobs")
    return [_fact(a, a.events.all(), a.jobs.all()) for a in qs]


def load_cached():
    facts = cache.get(KEY)
    if facts is None:
        facts = load_prefetched()
        cache.set(KEY, facts, 300)
    return facts


def measure():
    cache.delete(KEY)
    load_cached()
    out = []
    for name, fn in [("One query per row", load_one_by_one), ("prefetch_related", load_prefetched),
                     ("Cached", load_cached)]:
        with CaptureQueriesContext(connection) as q:
            t = time.perf_counter()
            fn()
            ms = (time.perf_counter() - t) * 1000
        out.append({"way": name, "queries": len(q), "ms": round(ms, 1)})
    return out
