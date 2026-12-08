"""Three fictional escalations. All addresses are documentation ranges; all names are invented."""
from __future__ import annotations

from typing import Any


def _n(nid: str, name: str, version: str, os_: str, ip: str, user: str, tags: list[str], role: str = "node") -> dict:
    return {"id": nid, "name": name, "version": version, "os": os_, "ip": ip, "user": user, "tags": tags, "role": role}


NC_EASY = """Report:
\t* UDP: true
\t* IPv4: yes, {pub}
\t* IPv6: no
\t* MappingVariesByDestIP: false
\t* HairPinning: true
\t* PortMapping:
\t* Nearest DERP: New York City
\t* DERP latency:
\t\t- nyc: 5.2ms  (New York City)
\t\t- sfo: 71.0ms (San Francisco)
\t\t- fra: 88.4ms (Frankfurt)"""

NC_HARD = """Report:
\t* UDP: true
\t* IPv4: yes, {pub}
\t* IPv6: no
\t* MappingVariesByDestIP: true
\t* HairPinning: false
\t* PortMapping:
\t* Nearest DERP: {derp}
\t\t- {code}: 4.1ms ({derp})
\t\t- fra: 96.0ms (Frankfurt)"""


def _harbor() -> dict[str, Any]:
    ny, la = "depot-ny-gw", "depot-la-gw"
    logs = [
        f"2026-12-02T14:00:02Z {ny} meshd: Version 1.78.1 linux/amd64, node n7Qd2KxYV21CNTRL",
        f"2026-12-02T14:00:03Z {ny} magicsock: listening on 0.0.0.0:41641 (udp)",
        f"2026-12-02T14:00:05Z {ny} magicsock: endpoints changed: 203.0.113.10:41200 (stun), "
        "203.0.113.10:41377 (stun), 192.168.10.21:41641 (local)",
        f"2026-12-02T14:00:06Z {ny} magicsock: derp-1 connected; home is nyc",
        f"2026-12-02T14:00:09Z {ny} magicsock: disco: [3Zr9P] ping to 198.51.100.7:52011 sent",
        f"2026-12-02T14:00:12Z {ny} magicsock: disco: [3Zr9P] ping to 198.51.100.7:52011 timeout",
        f"2026-12-02T14:00:15Z {ny} magicsock: disco: [3Zr9P] ping to 198.51.100.7:52390 timeout",
        f"2026-12-02T14:00:19Z {ny} magicsock: [3Zr9P] no direct path after 6 attempts; relaying via DERP(nyc)",
        f"2026-12-02T14:05:19Z {ny} magicsock: [3Zr9P] still no direct path; relaying via DERP(nyc)",
        f"2026-12-02T14:10:19Z {ny} magicsock: [3Zr9P] still no direct path; relaying via DERP(nyc)",
        f"2026-12-02T14:00:03Z {la} meshd: Version 1.78.1 linux/amd64, node n3Zr9PmTa88CNTRL",
        f"2026-12-02T14:00:04Z {la} magicsock: listening on 0.0.0.0:41641 (udp)",
        f"2026-12-02T14:00:06Z {la} magicsock: endpoints changed: 198.51.100.7:52011 (stun), "
        "198.51.100.7:52390 (stun), 192.168.20.14:41641 (local)",
        f"2026-12-02T14:00:07Z {la} magicsock: derp-2 connected; home is sfo",
        f"2026-12-02T14:00:12Z {la} magicsock: disco: [7Qd2K] ping to 203.0.113.10:41200 timeout",
        f"2026-12-02T14:00:16Z {la} magicsock: disco: [7Qd2K] ping to 203.0.113.10:41377 timeout",
        f"2026-12-02T14:00:20Z {la} magicsock: [7Qd2K] no direct path after 6 attempts; relaying via DERP(sfo)",
        f"2026-12-02T14:05:20Z {la} magicsock: [7Qd2K] still no direct path; relaying via DERP(sfo)",
        f"2026-12-02T14:10:20Z {la} netmon: link change: eth0 up, default route 192.168.20.1",
    ]
    return {
        "id": "harbor", "name": "Harbor: file sync is slow", "ticket": "https://tickets.example.invalid/ESC-4417",
        "tagline": "Two depot gateways, sync crawling, mesh ping says 'via DERP'",
        "notes": [
            {"id": "n1", "date": "2026-12-02", "who": "Customer (IT lead)",
             "text": "Nightly file sync between the New York and Los Angeles depots went from 4 minutes to over an hour."},
            {"id": "n2", "date": "2026-12-02", "who": "Support",
             "text": "mesh ping from NY to LA answers 'via DERP(nyc)' every time, never a direct address."},
            {"id": "n3", "date": "2026-12-02", "who": "Customer (IT lead)",
             "text": "Both sites sit behind the same make of edge router, we changed nothing in weeks."},
        ],
        "nodes": [_n("n7Qd2KxYV21CNTRL", ny, "1.78.1", "linux", "192.168.10.21", "ops@harbor.example", ["tag:gw"]),
                  _n("n3Zr9PmTa88CNTRL", la, "1.78.1", "linux", "192.168.20.14", "ops@harbor.example", ["tag:gw"])],
        "netchecks": {ny: NC_HARD.format(pub="203.0.113.10:41200", derp="New York City", code="nyc"),
                      la: NC_HARD.format(pub="198.51.100.7:52011", derp="San Francisco", code="sfo")},
        "logs": logs,
    }


def _alder() -> dict[str, Any]:
    pg, app, bi, bo, ct = "pg-primary", "app-01", "bi-laptop-ana", "bi-laptop-bo", "contractor-mbp"
    logs = [
        f"2026-12-03T09:12:40Z {pg} meshd: Version 1.78.1 linux/amd64, node nPg5Hk2LdQ1CNTRL",
        f"2026-12-03T09:12:41Z {pg} magicsock: [aN4a] direct path established 198.51.100.40:41641",
        f"2026-12-03T09:20:11Z {pg} netfilter: accepted src=app-01(100.64.0.7) dst=pg-primary(100.64.0.5):5432 proto=tcp",
        f"2026-12-03T09:31:02Z {pg} netfilter: dropped by ACL: src=bi-laptop-ana(100.64.3.8) "
        "dst=pg-primary(100.64.0.5):5432 proto=tcp",
        f"2026-12-03T09:31:03Z {pg} netfilter: dropped by ACL: src=bi-laptop-ana(100.64.3.8) "
        "dst=pg-primary(100.64.0.5):5432 proto=tcp",
        f"2026-12-03T09:31:05Z {pg} netfilter: dropped by ACL: src=bi-laptop-ana(100.64.3.8) "
        "dst=pg-primary(100.64.0.5):5432 proto=tcp",
        f"2026-12-03T09:44:19Z {pg} netfilter: dropped by ACL: src=bi-laptop-ana(100.64.3.8) "
        "dst=pg-primary(100.64.0.5):5432 proto=tcp",
        f"2026-12-03T09:44:52Z {bi} magicsock: [nPg5H] direct path established 203.0.113.55:41641",
        f"2026-12-03T09:45:10Z {bi} dns: resolved pg-primary.alder.ts.example -> 100.64.0.5",
    ]
    return {
        "id": "alder", "name": "Alder: BI tool cannot reach the database", "ticket": "https://tickets.example.invalid/ESC-4431",
        "tagline": "Ping and name lookup work, the connection to port 5432 times out",
        "notes": [
            {"id": "n1", "date": "2026-12-03", "who": "Customer (data lead)",
             "text": "Ana's BI tool times out connecting to pg-primary on 5432. Ping works and the name resolves."},
            {"id": "n2", "date": "2026-12-03", "who": "Support",
             "text": "The application server reaches the same database on 5432 without trouble."},
            {"id": "n3", "date": "2026-12-03", "who": "Customer (data lead)",
             "text": "Contractors must stay out of the database. Nobody outside the data team should reach port 22 either."},
        ],
        "nodes": [_n("nPg5Hk2LdQ1CNTRL", pg, "1.78.1", "linux", "100.64.0.5", "dba@alder.example", ["tag:db"]),
                  _n("nApp1Wz8Ts0CNTRL", app, "1.78.1", "linux", "100.64.0.7", "svc-app@alder.example", ["tag:app"]),
                  _n("nBiA3Qm7Yp4CNTRL", bi, "1.78.1", "macos", "100.64.3.8", "ana@alder.example", []),
                  _n("nBiB6Ux2Vc9CNTRL", bo, "1.78.1", "windows", "100.64.3.9", "bo@alder.example", []),
                  _n("nCtr8Rj5Nd2CNTRL", ct, "1.78.1", "macos", "100.64.9.2", "sam@contractor.example", [])],
        "netchecks": {},
        "logs": logs,
        "acl": {
            "groups": {"group:analytics": ["ana@alder.example", "bo@alder.example"],
                       "group:ops": ["ops@alder.example", "dba@alder.example"]},
            "grants": [{"src": ["group:ops"], "dst": ["tag:db"], "ports": [22, 5432]},
                       {"src": ["tag:app"], "dst": ["tag:db"], "ports": [5432]}],
        },
        "must_deny": [
            {"src": ct, "dst": pg, "port": 5432, "why": "contractors stay out of the database (note n3)"},
            {"src": bi, "dst": pg, "port": 22, "why": "nobody outside the data team reaches port 22 (note n3)"},
            {"src": app, "dst": pg, "port": 22, "why": "the application server has no business on port 22"},
        ],
    }


def _kestrel() -> dict[str, Any]:
    logs: list[str] = []
    gor = [(0, 412), (1, 905), (2, 1930), (3, 4010), (4, 8300), (5, 16100)]
    for host, pid in (("kes-subnet-01", 931), ("kes-subnet-02", 877)):
        scale = 1 if host.endswith("01") else 1.1
        for h, g in gor:
            logs.append(f"2026-12-04T{10 + h:02d}:00:00Z {host} runtime: goroutines={int(g * scale)} "
                        f"heap_inuse={int(60 + g * scale / 40)}MB")
        logs.append(f"2026-12-04T15:41:12Z {host} netstack: subnet route 10.40.0.0/16 stalled, "
                    "connection reset by peer x312")
        logs.append(f"2026-12-04T15:44:30Z {host} kernel: oom-killer: Killed process {pid} (meshd)")
        logs.append(f"2026-12-04T15:44:41Z {host} meshd: Version 1.80.2 linux/amd64 started")
    return {
        "id": "kestrel", "name": "Kestrel: subnet routers keep dropping", "ticket": "https://tickets.example.invalid/ESC-4455",
        "tagline": "Every few hours a subnet router resets connections and is killed; restarting helps",
        "notes": [
            {"id": "n1", "date": "2026-12-04", "who": "Customer (platform lead)",
             "text": "Since we upgraded the subnet routers last week they drop out roughly every six hours."},
            {"id": "n2", "date": "2026-12-04", "who": "Support",
             "text": "Restarting meshd fixes it for another six hours. The routers are on 1.80.2."},
            {"id": "n3", "date": "2026-12-04", "who": "Customer (platform lead)",
             "text": "Our other nodes on the old version have not had this problem."},
        ],
        "nodes": [_n("nKs1Ab4Cd1CNTRL", "kes-subnet-01", "1.80.2", "linux", "10.40.0.11", "net@kestrel.example",
                     ["tag:router"], "subnet-router"),
                  _n("nKs2Ef7Gh2CNTRL", "kes-subnet-02", "1.80.2", "linux", "10.40.0.12", "net@kestrel.example",
                     ["tag:router"], "subnet-router"),
                  _n("nKs3Ij0Kl3CNTRL", "kes-subnet-03", "1.78.4", "linux", "10.40.0.13", "net@kestrel.example",
                     ["tag:router"], "subnet-router"),
                  _n("nKs4Mn3Op4CNTRL", "kes-subnet-04", "1.80.2", "linux", "10.41.0.11", "net@kestrel.example",
                     ["tag:router"], "subnet-router"),
                  _n("nKw1Qr6St5CNTRL", "kes-worker-01", "1.78.4", "linux", "10.40.1.21", "net@kestrel.example",
                     ["tag:worker"]),
                  _n("nKw2Uv9Wx6CNTRL", "kes-worker-02", "1.78.4", "linux", "10.40.1.22", "net@kestrel.example",
                     ["tag:worker"])],
        "netchecks": {"kes-subnet-01": NC_EASY.format(pub="203.0.113.77:41641"),
                      "kes-subnet-02": NC_EASY.format(pub="203.0.113.78:41641")},
        "logs": logs,
        "pprof": {"node": "kes-subnet-01", "kind": "goroutine", "total": 16100, "stacks": [
            {"count": 14388, "state": "chan send", "frame": "relayconn.(*Reader).pump"},
            {"count": 904, "state": "select", "frame": "relayconn.(*Pool).reap"},
            {"count": 520, "state": "IO wait", "frame": "net.(*netFD).Read"},
            {"count": 288, "state": "chan receive", "frame": "netstack.(*Forwarder).loop"}]},
        "followup": {
            "note": {"id": "n4", "date": "2026-12-05", "who": "Customer (platform lead)",
                     "text": "Attached: logs from kes-subnet-03, still on 1.78.4, same hours and same traffic."},
            "logs": [f"2026-12-04T{10 + h:02d}:00:00Z kes-subnet-03 runtime: goroutines={g} heap_inuse=61MB"
                     for h, g in enumerate([398, 405, 412, 401, 417, 409])],
        },
    }


CASES: dict[str, dict[str, Any]] = {c["id"]: c for c in (_harbor(), _alder(), _kestrel())}
ORDER = list(CASES)


def get(cid: str) -> dict[str, Any]:
    return CASES[cid]


def summary(c: dict[str, Any]) -> dict[str, Any]:
    return {"id": c["id"], "name": c["name"], "tagline": c["tagline"]}
