from django.core.management.base import BaseCommand
from django.db import connection, transaction

from dcim.models import Cable, Device, DeviceType, Interface, IPAddress, Prefix, Rack, Site

SITES = ["ams1", "fra1", "iad1", "sjc1"]
TYPES = [("Arista", "7050X3 leaf", 1), ("Juniper", "QFX10002 spine", 2), ("Dell", "R760 server", 2), ("Cisco", "C9300 mgmt", 1)]
RACKS_PER_SITE = 10
# Bottom-up (position, type index, role); U15 upward is left free for the walkthrough.
LAYOUT = [(1, 2, "server"), (3, 2, "server"), (5, 2, "server"), (7, 2, "server"), (9, 0, "leaf"), (10, 3, "mgmt"), (11, 1, "spine")]


@transaction.atomic
def seed(extra_addresses=60000):
    if Site.objects.exists():
        return
    types = [DeviceType.objects.create(vendor=v, model=m, u_size=u) for v, m, u in TYPES]
    sites = Site.objects.bulk_create([Site(name=n) for n in SITES])
    racks = Rack.objects.bulk_create([Rack(site=s, name=f"R{i:02d}") for s in sites for i in range(1, RACKS_PER_SITE + 1)])
    devices = Device.objects.bulk_create(
        [
            Device(name=f"{r.site.name}-{r.name.lower()}-{role}-u{pos:02d}", rack=r, device_type=types[t], position=pos, role=role)
            for r in racks
            for pos, t, role in LAYOUT
        ]
    )
    interfaces = Interface.objects.bulk_create([Interface(device=d, name=f"eth{i}") for d in devices for i in range(4)], batch_size=1000)
    by_device = {}
    for i in interfaces:
        by_device.setdefault(i.device_id, []).append(i)
    cables = []
    for n in range(0, len(devices), len(LAYOUT)):
        rack = devices[n : n + len(LAYOUT)]
        leaf = by_device[rack[4].pk]
        cables += [Cable(a=leaf[k], b=by_device[rack[k].pk][0]) for k in range(4)]
    Cable.objects.bulk_create(cables)
    for si, site in enumerate(sites):
        Prefix.objects.bulk_create([Prefix(site=site, cidr=f"10.{si}.{j}.0/24") for j in range(8)])
    IPAddress.objects.bulk_create(
        [
            IPAddress(address=f"10.{si}.{j}.{h}", interface=by_device[devices[si * 70 + j * 7 + h % 7].pk][1], dns_name="")
            for si in range(len(sites))
            for j in range(8)
            for h in range(1, 20 + 25 * j)
        ],
        batch_size=2000,
    )
    with connection.cursor() as cur:
        cur.execute(
            "INSERT INTO dcim_ipaddress (address, dns_name) SELECT '100.64.0.0'::inet + g, '' FROM generate_series(1, %s) g",
            [extra_addresses],
        )


class Command(BaseCommand):
    def handle(self, *args, **options):
        seed()
        with connection.cursor() as cur:
            cur.execute("ANALYZE")
