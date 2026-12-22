import io

import pytest
from django.core.management import call_command
from django.db import connection
from rq import SimpleWorker

from dcim import jobs, migration_check, performance, services
from dcim.models import Prefix, Report, WebhookDelivery

pytestmark = pytest.mark.django_db


def run_queue(conn):
    SimpleWorker([jobs.QUEUE], connection=conn).work(burst=True)


def test_report_runs_on_the_worker(api, queue_conn):
    r = api.post("/api/reports/")
    assert r.status_code == 202 and r.data["status"] == "queued"
    run_queue(queue_conn)
    report = Report.objects.get(pk=r.data["id"])
    assert (report.status, report.progress, report.result["prefixes"]) == ("done", 100, 32)


def test_unreachable_receiver_leaves_the_delivery_retrying(settings, queue_conn, django_capture_on_commit_callbacks):
    settings.RECEIVER_URL = "http://127.0.0.1:1/"
    with django_capture_on_commit_callbacks(execute=True):
        services.allocate_ip(Prefix.objects.first().pk, "retry.example")
    run_queue(queue_conn)
    delivery = WebhookDelivery.objects.latest("pk")
    assert (delivery.status, delivery.attempts) == ("retrying", 1)
    assert delivery.signature.startswith("sha256=")


def test_receiver_rejects_a_bad_signature(api, queue_conn):
    assert api.post("/api/receiver/", {"a": 1}, format="json", HTTP_X_SIGNATURE="sha256=00").status_code == 401


def test_tuned_query_uses_one_statement_for_the_same_rows():
    result = performance.orm_comparison()
    assert result["same_result"] and result["tuned"]["queries"] == 1
    assert result["naive"]["queries"] > performance.PAGE


def test_prefix_lookup_uses_an_index():
    result = performance.index_comparison("10.0.0.0/24")
    # Which index wins depends on table statistics; the GiST one must exist either way.
    with connection.cursor() as cur:
        cur.execute("SELECT count(*) FROM pg_indexes WHERE indexname = 'dcim_ip_gist'")
        assert cur.fetchone()[0] == 1
    assert "Index" in "\n".join(result["with_index"]["plan"])
    assert "Seq Scan" in "\n".join(result["without_index"]["plan"])


def test_shipped_migrations_are_safe_on_large_tables():
    sql = call_command("sqlmigrate", "dcim", "0002", stdout=io.StringIO())
    assert migration_check.check(sql, large_tables=["dcim_ipaddress"]) == []
    assert migration_check.check("CREATE INDEX i ON dcim_ipaddress (dns_name)")[0]["rule"] == "index-not-concurrent"


def test_health(api, queue_conn):
    assert api.get("/health").json()["database"] == "ok"
