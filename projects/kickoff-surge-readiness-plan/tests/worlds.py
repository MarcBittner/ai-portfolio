"""Small worlds whose numbers can be worked out on paper."""
from dataclasses import replace
from datetime import date

from surge.model import Cluster, Database, Lever, Policy, Service, Wave, World

LEVERS = {
    "autoscaling": Lever("SRE", hours=2), "pause": Lever("Media", hours=2), "pool": Lever("Ticketing", days=1),
    "node-max": Lever("Cloud", days=1), "db-connections": Lever("Cloud", days=2), "quota": Lever("Cloud", days=3),
}


def svc(name="shop", **kw):
    base = Service(name=name, cls="critical", priority=1000, signal="viewers", per_pod=100, ready_s=60, cpu=1000,
                   burst=1.0, min=2, max=100, target=0.5, slo=99.9)
    return replace(base, **kw)


def policy(**kw):
    base = Policy(time_zone="America/New_York", freeze_hours=6, headroom=0, usd_per_vcpu_hour=0.05, vcpu_elsewhere=0,
                  vcpu_reserved_per_node=0, node_ready_s=120, db_reserved=0, spend_share={}, pausable=("can-wait",),
                  levers=LEVERS)
    return replace(base, **kw)


def world(*services, waves=None, dbs=(), nodes=(50, 100), quota=10000, **pol):
    # 1,500 viewers arrive in a straight line from 18:50 to 19:05: 100 more every minute.
    waves = waves or (Wave(19 * 60, "7:00 pm Eastern", 1, 1500, 0),)
    return World(date(2027, 11, 5), waves, services, Cluster("main", "m6i.xlarge", 4, nodes[0], nodes[1], quota),
                 tuple(Database(*d) for d in dbs), policy(**pol))
