"""Normalise four raw shapes into one OCSF-style event, enrich it, and load it into SQL.
A record that lacks a required field goes to a dead-letter list instead of disappearing."""

import sqlite3

COLUMNS = ["id", "minute", "class", "source", "user", "host", "src_ip", "dst_port", "process", "parent", "cmdline", "api", "query", "query_len", "status", "bytes_out", "asset_tier", "intel"]
INTEL = {"203.0.113.66": "known password-spray host", "badcdn.test": "newly registered domain"}
SERVICE_ASSETS = ("SRV-", "10.20.1.")
CLASS_NAMES = {
    "process_activity": "Process Activity (1007)",
    "network_activity": "Network Activity (4001)",
    "dns_activity": "DNS Activity (4003)",
    "api_activity": "API Activity (6003)",
    "authentication": "Authentication (3002)",
}


def _minute(ts: str) -> int:
    return int(ts[11:13]) * 60 + int(ts[14:16])


def normalize(source: str, r: dict) -> dict:
    """Raises KeyError when the record lacks a required field."""
    e = dict.fromkeys(COLUMNS, "")
    e.update(source=source, bytes_out=0, dst_port=0, query_len=0)
    if source == "edr":
        e.update(
            id=r["event_id"],
            minute=_minute(r["timestamp"]),
            **{"class": "process_activity"},
            host=r["ComputerName"],
            user=r["UserName"],
            process=r["ImageFileName"],
            parent=r["ParentBaseFileName"],
            cmdline=r["CommandLine"],
        )
    elif source == "ndr":
        q = r.get("query", "")
        e.update(
            id=r["uid"],
            minute=_minute(r["ts"]),
            **{"class": "dns_activity" if q else "network_activity"},
            src_ip=r["id.orig_h"],
            dst_port=r["id.resp_p"],
            query=q,
            query_len=len(q.split(".")[0]) if q else 0,
            bytes_out=r["orig_bytes"],
        )
    elif source == "cloud":
        e.update(
            id=r["eventID"],
            minute=_minute(r["eventTime"]),
            **{"class": "api_activity"},
            user=r["userIdentity"]["userName"],
            src_ip=r["sourceIPAddress"],
            api=r["eventName"],
            status="failure" if r.get("errorCode") else "success",
        )
    elif source == "idp":
        e.update(id=r["uuid"], minute=_minute(r["published"]), **{"class": "authentication"}, user=r["actor"]["alternateId"], src_ip=r["client"]["ipAddress"], status=r["outcome"]["result"].lower())
    else:
        raise KeyError(f"unknown source {source}")
    return enrich(e)


def enrich(e: dict) -> dict:
    e["asset_tier"] = "server" if e["host"].startswith(SERVICE_ASSETS) or e["src_ip"].startswith(SERVICE_ASSETS) else "workstation"
    e["intel"] = next((note for key, note in INTEL.items() if key == e["src_ip"] or e["query"].endswith(key)), "")
    return e


def run(raw: list[dict]) -> tuple[list[dict], list[dict]]:
    good, dead = [], []
    for item in raw:
        try:
            good.append(normalize(item["source"], item["raw"]))
        except (KeyError, TypeError, ValueError) as exc:
            dead.append({"source": item["source"], "raw": item["raw"], "reason": f"missing field {exc}"})
    return good, dead


def database(events: list[dict]) -> sqlite3.Connection:
    db = sqlite3.connect(":memory:")
    cols = ", ".join(f'"{c}"' for c in COLUMNS)
    db.execute(f"CREATE TABLE events ({cols})")
    db.executemany(f"INSERT INTO events VALUES ({','.join('?' * len(COLUMNS))})", [[e.get(c, "") for c in COLUMNS] for e in events])
    return db
