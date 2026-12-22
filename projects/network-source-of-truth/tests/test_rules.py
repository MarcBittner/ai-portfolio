from concurrent.futures import ThreadPoolExecutor

import pytest
from django.db import connections

from dcim import services
from dcim.models import ChangeLog, Device, DeviceType, Interface, IPAddress, Prefix, Rack, Site

pytestmark = pytest.mark.django_db


def test_overlap_and_bounds_are_refused(api):
    rack = Rack.objects.first()
    server = DeviceType.objects.get(u_size=2, vendor="Dell")
    for position in (2, 42):
        r = api.post("/api/devices/", {"name": "x", "rack": rack.pk, "device_type": server.pk, "position": position}, format="json")
        assert r.status_code == 409
    assert not Device.objects.filter(name="x").exists()


def test_free_space_is_accepted_and_logged(api):
    rack = Rack.objects.first()
    server = DeviceType.objects.get(vendor="Dell")
    r = api.post("/api/devices/", {"name": "new-1", "rack": rack.pk, "device_type": server.pk, "position": 20}, format="json")
    assert r.status_code == 201
    assert ChangeLog.objects.get(object_type="device", object_id=r.data["id"]).after["position"] == 20


def test_cable_cannot_reuse_an_interface():
    used = Interface.objects.filter(cable_a__isnull=False).first()
    free = Interface.objects.filter(cable_a__isnull=True, cable_b__isnull=True).exclude(device=used.device).first()
    with pytest.raises(services.RuleError, match="already cabled"):
        services.connect(used.pk, free.pk)


@pytest.mark.django_db(transaction=True)
def test_concurrent_allocations_get_distinct_addresses():
    site, _ = Site.objects.get_or_create(name="race")
    prefix = Prefix.objects.create(site=site, cidr="192.0.2.0/27")

    def take(_):
        try:
            return services.allocate_ip(prefix.pk).address
        finally:
            connections.close_all()

    try:
        with ThreadPoolExecutor(8) as pool:
            got = list(pool.map(take, range(16)))
        assert len(set(got)) == 16
    finally:
        IPAddress.objects.filter(address__startswith="192.0.2.").delete()
        site.delete()
