import hmac
import json
from functools import wraps

import redis
from django.conf import settings
from django.db import IntegrityError, connection
from django.http import JsonResponse
from django.shortcuts import render
from rest_framework import generics
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rq import Worker

from . import jobs, migration_check, performance, services
from .models import ChangeLog, Device, DeviceType, Prefix, Rack, Report, WebhookDelivery
from .serializers import (
    ChangeSerializer,
    DeliverySerializer,
    DeviceSerializer,
    PrefixSerializer,
    RackSerializer,
    ReportSerializer,
)

MAX_REPORTS_ACTIVE = 3


def index(request):
    return render(request, "dcim/index.html")


def health(request):
    checks = {}
    try:
        with connection.cursor() as cur:
            cur.execute("SELECT 1")
        checks["database"] = "ok"
    except Exception:
        checks["database"] = "down"
    try:
        conn = redis.Redis.from_url(settings.REDIS_URL, socket_timeout=2)
        checks["queue"] = "ok" if conn.ping() else "down"
        checks["workers"] = len(Worker.all(connection=conn))
    except redis.RedisError:
        checks["queue"] = "down"
    ok = checks["database"] == "ok" and checks["queue"] == "ok"
    return JsonResponse({"status": "ok" if ok else "degraded", **checks}, status=200 if ok else 503)


def rules(view):
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        try:
            return view(request, *args, **kwargs)
        except services.RuleError as err:
            return Response({"error": str(err)}, status=409)
        except (KeyError, TypeError, ValueError, IntegrityError):
            return Response({"error": "invalid request body"}, status=400)

    return wrapped


class RackList(generics.ListAPIView):
    queryset = Rack.objects.select_related("site").order_by("pk")
    serializer_class = RackSerializer


class PrefixList(generics.ListAPIView):
    queryset = Prefix.objects.select_related("site").order_by("pk")
    serializer_class = PrefixSerializer


class ChangeList(generics.ListAPIView):
    queryset = ChangeLog.objects.order_by("-pk")
    serializer_class = ChangeSerializer


class DeliveryList(generics.ListAPIView):
    queryset = WebhookDelivery.objects.select_related("change").order_by("-pk")
    serializer_class = DeliverySerializer


@api_view(["GET", "POST"])
@rules
def devices(request):
    if request.method == "POST":
        d = request.data
        device = services.place_device(str(d["name"]), int(d["rack"]), int(d["device_type"]), int(d["position"]), str(d.get("role", "server")))
        return Response(DeviceSerializer(device).data, status=201)
    qs = Device.objects.select_related("device_type").order_by("rack_id", "-position")
    if request.query_params.get("rack"):
        qs = qs.filter(rack_id=int(request.query_params["rack"]))
    return Response(DeviceSerializer(qs[:100], many=True).data)


@api_view(["POST"])
@rules
def move(request, pk):
    return Response(DeviceSerializer(services.move_device(pk, int(request.data["position"]))).data)


@api_view(["GET"])
def device_types(request):
    return Response(list(DeviceType.objects.order_by("pk").values("id", "vendor", "model", "u_size")))


@api_view(["POST"])
@rules
def allocate(request, pk):
    ip = services.allocate_ip(pk, str(request.data.get("dns_name", "")))
    return Response({"id": ip.pk, "address": ip.address, "dns_name": ip.dns_name}, status=201)


@api_view(["POST"])
def reports(request):
    if Report.objects.filter(status__in=["queued", "running"]).count() >= MAX_REPORTS_ACTIVE:
        return Response({"error": "reports already queued"}, status=429)
    report = Report.objects.create()
    jobs.enqueue_report(report.pk)
    return Response(ReportSerializer(report).data, status=202)


class ReportDetail(generics.RetrieveAPIView):
    queryset = Report.objects.all()
    serializer_class = ReportSerializer


# The built-in receiver stands in for a downstream system, so no caller-supplied URL is ever fetched.
@api_view(["GET", "POST"])
def receiver(request):
    conn = redis.Redis.from_url(settings.REDIS_URL, socket_timeout=2)
    if request.method == "GET":
        return Response([json.loads(x) for x in conn.lrange("receiver:log", 0, 9)])
    body = request.body
    if not hmac.compare_digest(request.headers.get("X-Signature", ""), jobs.sign(body)):
        return Response({"error": "bad signature"}, status=401)
    if conn.getdel("receiver:fail_next"):
        return Response({"error": "simulated outage"}, status=503)
    conn.lpush("receiver:log", body)
    conn.ltrim("receiver:log", 0, 49)
    return Response({"accepted": True})


@api_view(["POST"])
def fail_next(request):
    redis.Redis.from_url(settings.REDIS_URL, socket_timeout=2).set("receiver:fail_next", "1", ex=300)
    return Response({"armed": True})


@api_view(["GET"])
def orm_performance(request):
    return Response(performance.orm_comparison())


@api_view(["GET"])
def index_performance(request):
    prefix = Prefix.objects.order_by("pk").first()
    return Response(performance.index_comparison(prefix.cidr))


@api_view(["POST"])
def check_migration(request):
    sql = str(request.data.get("sql", ""))[:5000]
    return Response({"findings": migration_check.check(sql)})
