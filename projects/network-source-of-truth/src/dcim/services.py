"""Business rules. Every write goes through here so the API, jobs and seed share one set of checks."""

import ipaddress

from django.db import connection, transaction

from . import jobs
from .models import Cable, ChangeLog, Device, DeviceType, Interface, IPAddress, Prefix, Rack, WebhookDelivery


class RuleError(Exception):
    pass


def record_change(obj, action, before, after):
    change = ChangeLog.objects.create(object_type=obj._meta.model_name, object_id=obj.pk, action=action, before=before, after=after)
    delivery = WebhookDelivery.objects.create(change=change)
    transaction.on_commit(lambda: jobs.enqueue_webhook(delivery.pk))
    return change


def device_state(d):
    return {"name": d.name, "rack": d.rack_id, "position": d.position, "device_type": d.device_type_id, "role": d.role}


def check_fits(rack, device_type, position, ignore_pk=None):
    top = position + device_type.u_size - 1
    if position < 1 or top > rack.u_height:
        raise RuleError(f"U{position}-U{top} is outside a {rack.u_height}U rack")
    for other in Device.objects.filter(rack=rack).exclude(pk=ignore_pk).select_related("device_type"):
        other_top = other.position + other.device_type.u_size - 1
        if position <= other_top and other.position <= top:
            raise RuleError(f"U{position}-U{top} overlaps {other.name} at U{other.position}-U{other_top}")


@transaction.atomic
def place_device(name, rack_id, device_type_id, position, role="server"):
    # Locking the rack row serialises placements, so two requests cannot both pass the overlap check.
    rack = Rack.objects.select_for_update().filter(pk=rack_id).first()
    device_type = DeviceType.objects.filter(pk=device_type_id).first()
    if not rack or not device_type:
        raise RuleError("unknown rack or device type")
    if not name or len(name) > 80 or Device.objects.filter(name=name).exists():
        raise RuleError("device name must be present, unique and at most 80 characters")
    check_fits(rack, device_type, position)
    device = Device.objects.create(name=name, rack=rack, device_type=device_type, position=position, role=role[:30])
    record_change(device, "create", None, device_state(device))
    return device


@transaction.atomic
def move_device(device_id, position):
    found = Device.objects.filter(pk=device_id).first()
    if not found:
        raise RuleError("unknown device")
    rack = Rack.objects.select_for_update().get(pk=found.rack_id)
    device = Device.objects.select_related("device_type").get(pk=device_id)
    before = device_state(device)
    check_fits(rack, device.device_type, position, ignore_pk=device.pk)
    device.position = position
    device.save(update_fields=["position"])
    record_change(device, "update", before, device_state(device))
    return device


@transaction.atomic
def connect(a_id, b_id):
    if a_id == b_id:
        raise RuleError("a cable needs two different interfaces")
    ends = {i.pk: i for i in Interface.objects.select_for_update().filter(pk__in=[a_id, b_id]).order_by("pk")}
    if len(ends) != 2:
        raise RuleError("unknown interface")
    if ends[a_id].device_id == ends[b_id].device_id:
        raise RuleError("both ends are on the same device")
    used = Cable.objects.filter(a_id__in=ends) | Cable.objects.filter(b_id__in=ends)
    if used.exists():
        raise RuleError("interface already cabled")
    cable = Cable.objects.create(a_id=a_id, b_id=b_id)
    record_change(cable, "create", None, {"a": a_id, "b": b_id})
    return cable


@transaction.atomic
def allocate_ip(prefix_id, dns_name=""):
    prefix = Prefix.objects.filter(pk=prefix_id).first()
    if not prefix:
        raise RuleError("unknown prefix")
    with connection.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(%s, %s)", [1, prefix.pk])
        cur.execute("SELECT host(address) FROM dcim_ipaddress WHERE address <<= %s::inet", [prefix.cidr])
        used = {row[0] for row in cur.fetchall()}
    for host in ipaddress.ip_network(prefix.cidr).hosts():
        if str(host) not in used:
            ip = IPAddress.objects.create(address=str(host), dns_name=dns_name[:120])
            record_change(ip, "create", None, {"address": str(host), "dns_name": ip.dns_name})
            return ip
    raise RuleError(f"{prefix.cidr} is full")
