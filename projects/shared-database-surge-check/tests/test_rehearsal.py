"""The scaling rule by hand, and the rehearsal itself against real PostgreSQL and PgBouncer where both are installed."""

import asyncio

import pytest

from surgecheck import changes, rehearsal
from surgecheck.budget import Load, check

SITE = "northbay-hospitals"
LOAD = Load(learners=6000, seconds_between_pages=30, page_ms=600, database_ms=180)

real = pytest.mark.skipif(not rehearsal.available(), reason="needs the postgres and pgbouncer programs")


def requested():
    return changes.set_max_replicas(changes.sample(), SITE, 12)


def pooled():
    return changes.apply(requested(), "pool", SITE, LOAD)


def fixed():
    return changes.apply(pooled(), "site_settings", SITE, LOAD)


def test_scale_keeps_the_answer():
    # 459 of 395 at one to ten: 46 of 40, still too many. Behind the pooler one to nine: 23 of 44.
    p = rehearsal.plan(check(requested(), SITE, LOAD))
    assert (p.scale, p.usable, p.total) == (10, 40, 46)
    assert sum(n.workers for n in p.neighbours if not n.pooled) + p.site_workers + p.neighbour_pool == 46
    p = rehearsal.plan(check(fixed(), SITE, LOAD))
    assert (p.scale, p.usable, p.total) == (9, 44, 23)


def test_a_narrow_miss_is_not_rounded_away():
    files = changes.set_parameter(requested(), "shared-03", "max_connections", 459)  # usable 454, needs 459
    p = rehearsal.plan(check(files, SITE, LOAD))
    assert p.total > p.usable


def test_a_narrow_fit_is_not_rounded_into_a_miss():
    files = changes.set_parameter(requested(), "shared-03", "max_connections", 464)  # usable 459, needs 459
    p = rehearsal.plan(check(files, SITE, LOAD))
    assert p.total <= p.usable


def test_many_sites_are_grouped():
    import re

    files = requested()
    block = files["sites"][files["sites"].index("apiVersion: v1\nkind: ConfigMap\nmetadata:\n  name: rimu") :]
    copies = [re.sub(r"\b(name|value): (rimu.council)", rf"\g<1>: \g<2>{i}", block) for i in range(30)]
    copies = [c.split("---\napiVersion: v1\nkind: ConfigMap\nmetadata:\n  name: coastal")[0] for c in copies]
    files["sites"] += "---\n" + "\n".join(copies)
    r = check(files, SITE, LOAD)
    assert len(r.neighbours) == 37
    p = rehearsal.plan(r)
    assert len(p.neighbours) <= 8 and p.total <= rehearsal.MOST_CONNECTIONS + 1


@real
def test_requested_change_refuses_the_neighbours():
    out = asyncio.run(rehearsal.run(check(requested(), SITE, LOAD)))
    assert out["neighbours"]["refused"] > 0
    assert any("connection slots" in line or "too many clients" in line for line in out["log"])
    assert out["agrees"] is True


@real
def test_pooler_alone_spares_the_neighbours_but_breaks_cron():
    out = asyncio.run(rehearsal.run(check(pooled(), SITE, LOAD)))
    assert out["neighbours"]["refused"] == 0
    assert out["cron"]["twice"] + out["cron"]["locks_left"] > 0
    assert out["cron"]["exports_failed"] > 0
    assert out["agrees"] is True


@real
def test_recovery():
    out = asyncio.run(rehearsal.run(check(fixed(), SITE, LOAD)))
    assert out["neighbours"]["refused"] == 0 and out["neighbours"]["served"] > 50
    assert out["cron"] == {"due": 10, "once": 10, "twice": 0, "never": 0, "locks_left": 0, "exports_failed": 0}
    assert out["agrees"] is True


@real
def test_this_pooler_accepts_the_options_string():
    files = fixed()
    files["config"] = files["config"].replace("'dbhandlesoptions' => true", "'dbhandlesoptions' => false")
    r = check(files, SITE, LOAD)
    assert r.verdict == "go" and "startup_options" in [f.code for f in r.findings]
    out = asyncio.run(rehearsal.run(r))
    assert out["site"]["served"] > 0 and out["site"]["refused"] == 0
