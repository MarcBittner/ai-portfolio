"""Background work on RQ: signed webhook delivery with retries, and the prefix utilisation report."""

import hashlib
import hmac
import json
import urllib.error
import urllib.request

import redis
from django.conf import settings
from django.db import connection
from django.utils import timezone
from rq import Queue, Retry

from .models import Report, Site, WebhookDelivery

QUEUE = "default"


def queue():
    return Queue(QUEUE, connection=redis.Redis.from_url(settings.REDIS_URL, socket_timeout=5))


def enqueue_webhook(delivery_id):
    queue().enqueue(deliver_webhook, delivery_id, retry=Retry(max=3, interval=[2, 5, 10]), result_ttl=60)


def enqueue_report(report_id):
    queue().enqueue(utilisation_report, report_id, result_ttl=60)


def sign(body):
    return "sha256=" + hmac.new(settings.WEBHOOK_SECRET.encode(), body, hashlib.sha256).hexdigest()


def deliver_webhook(delivery_id):
    delivery = WebhookDelivery.objects.select_related("change").get(pk=delivery_id)
    c = delivery.change
    body = json.dumps(
        {"delivery": delivery.pk, "event": f"{c.object_type}.{c.action}", "id": c.object_id, "before": c.before, "after": c.after},
        sort_keys=True,
    ).encode()
    delivery.attempts += 1
    delivery.signature = sign(body)
    req = urllib.request.Request(settings.RECEIVER_URL, data=body, headers={"Content-Type": "application/json", "X-Signature": delivery.signature})
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            delivery.response_code, delivery.status = resp.status, "delivered"
    except urllib.error.HTTPError as err:
        delivery.response_code, delivery.status = err.code, "retrying" if delivery.attempts < 4 else "failed"
        raise
    except OSError:
        delivery.response_code, delivery.status = None, "retrying" if delivery.attempts < 4 else "failed"
        raise
    finally:
        delivery.save(update_fields=["attempts", "signature", "response_code", "status"])


UTILISATION_SQL = """
SELECT p.cidr::text, COUNT(i.id), (2 ^ (32 - masklen(p.cidr)) - 2)::int
FROM dcim_prefix p LEFT JOIN dcim_ipaddress i ON i.address <<= p.cidr::inet
WHERE p.site_id = %s GROUP BY p.id ORDER BY p.cidr
"""


def utilisation_report(report_id):
    report = Report.objects.get(pk=report_id)
    report.status, report.started_at = "running", timezone.now()
    report.save(update_fields=["status", "started_at"])
    rows, sites = [], list(Site.objects.order_by("name"))
    try:
        for n, site in enumerate(sites, 1):
            with connection.cursor() as cur:
                cur.execute(UTILISATION_SQL, [site.pk])
                rows += [
                    {"site": site.name, "prefix": cidr, "used": used, "size": size, "percent": round(100 * used / size, 1)}
                    for cidr, used, size in cur.fetchall()
                ]
            report.progress = round(100 * n / len(sites))
            report.save(update_fields=["progress"])
        report.result = {"prefixes": len(rows), "addresses": sum(r["used"] for r in rows), "top": sorted(rows, key=lambda r: -r["percent"])[:8]}
        report.status = "done"
    except Exception:
        report.status = "failed"
        raise
    finally:
        report.finished_at = timezone.now()
        report.save(update_fields=["status", "result", "finished_at"])
