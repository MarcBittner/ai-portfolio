"""Small logs written by hand. Each line: time, service.operation, home, version, then what that operation needs."""
import json


def log(text: str, home: str = "H1") -> str:
    out = []
    for raw in filter(str.strip, text.splitlines()):
        clock, kind, ver, *rest = raw.split()
        svc, op = kind.split(".")
        ms = "" if "." in clock else ".000"
        row = {"ts": f"2026-03-12T{clock}{ms}Z", "svc": svc, "op": op, "home": home, "ver": int(ver[1:])}
        for item in rest:
            key, value = item.split("=")
            row[key] = float(value) if key in ("price", "ms", "ttl_s") else value
        out.append(json.dumps(row))
    return "\n".join(out)


START = """
08:00:00 store.checkpoint v5 status=for_sale price=500000
"""

# v7 (pending) is written first, then the older v6 arrives and wins.
LATE_AT_STORE = START + """
08:10:00 feed.published v6 status=for_sale price=490000
08:12:00 feed.published v7 status=pending price=490000
08:12:05 feed.received v7 status=pending price=490000 msg=m2
08:12:06 store.write v7 msg=m2
08:12:07 index.write v7 msg=m2
08:12:07 page.evict v7 msg=m2
08:14:05 feed.received v6 status=for_sale price=490000 msg=m1
08:14:06 store.write v6 msg=m1
08:14:07 index.write v6 msg=m1
08:14:07 page.evict v6 msg=m1
08:50:00 page.fill v6 ms=40 ttl_s=1800
"""

# The store is right. The two index writes swap places.
LATE_AT_INDEX = START + """
08:10:00 feed.published v6 status=for_sale price=490000
08:10:05 feed.published v7 status=pending price=490000
08:10:06 feed.received v6 status=for_sale price=490000 msg=m1
08:10:07 store.write v6 msg=m1
08:10:07 page.evict v6 msg=m1
08:10:08 feed.received v7 status=pending price=490000 msg=m2
08:10:09 store.write v7 msg=m2
08:10:09 page.evict v7 msg=m2
08:10:10 index.write v7 msg=m2
08:10:20 index.write v6 msg=m1
08:50:00 page.fill v7 ms=40 ttl_s=1800
"""

INDEX_FAILED = START + """
08:10:00 feed.published v6 status=sold price=495000
08:10:01 feed.received v6 status=sold price=495000 msg=m1
08:10:02 store.write v6 msg=m1
08:10:02 page.evict v6 msg=m1
08:10:03 index.write v6 msg=m1 result=error error=timeout
08:50:00 page.fill v6 ms=40 ttl_s=1800
"""

# The page read v5 at 08:10:01.900, the write landed at 08:10:02, and v5 was put in the cache after the evict.
STALE_FILL = START + """
08:10:00 feed.published v6 status=pending price=500000
08:10:01 feed.received v6 status=pending price=500000 msg=m1
08:10:02 store.write v6 msg=m1
08:10:02.050 page.evict v6 msg=m1
08:10:02.300 page.fill v5 ms=400 ttl_s=1800
08:10:03 index.write v6 msg=m1
08:35:00 page.hit v5
"""

EVICT_FAILED = START + """
08:09:00 page.fill v5 ms=40 ttl_s=1800
08:10:00 feed.published v6 status=pending price=500000
08:10:01 feed.received v6 status=pending price=500000 msg=m1
08:10:02 store.write v6 msg=m1
08:10:02.050 page.evict v6 msg=m1 result=error error=refused
08:10:03 index.write v6 msg=m1
08:35:00 page.hit v5
"""

NEVER_RECEIVED = START + """
08:10:00 feed.published v6 status=pending price=500000
08:50:00 page.fill v5 ms=40 ttl_s=1800
"""

SAME_VERSION_TWICE = START + """
08:10:00 feed.published v6 status=pending price=500000
08:10:01 feed.received v6 status=pending price=500000 msg=m1
08:10:02 store.write v6 msg=m1
08:10:02 page.evict v6 msg=m1
08:10:03 index.write v6 msg=m1
08:12:01 feed.received v6 status=for_sale price=480000 msg=m2
08:12:02 store.write v6 msg=m2
08:12:02 page.evict v6 msg=m2
08:12:03 index.write v6 msg=m2
08:50:00 page.fill v6 ms=40 ttl_s=1800
"""

# v6 failed at the index and v7 healed it ten seconds later. A blind retry of v6 at +30 s breaks it again.
HEALED_BY_NEXT = START + """
08:10:00 feed.published v6 status=for_sale price=490000
08:10:01 feed.received v6 status=for_sale price=490000 msg=m1
08:10:02 store.write v6 msg=m1
08:10:02 page.evict v6 msg=m1
08:10:03 index.write v6 msg=m1 result=error error=timeout
08:10:10 feed.published v7 status=pending price=490000
08:10:11 feed.received v7 status=pending price=490000 msg=m2
08:10:12 store.write v7 msg=m2
08:10:12 page.evict v7 msg=m2
08:10:13 index.write v7 msg=m2
08:50:00 page.fill v7 ms=40 ttl_s=1800
"""
