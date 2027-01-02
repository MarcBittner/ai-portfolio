"""Hourly use per database user, read from snapshots in the shape of pg_stat_statements."""

import csv
import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


@dataclass
class Platform:
    clients: list
    use: dict  # user -> {"cpu": processors per hour, "reads": per hour, "writes": 4 KB units per hour}
    server: list  # processors busy on the whole server, per hour
    marked: set  # hours whose use was spread because a snapshot is missing
    nobody: str
    nobody_memory: float
    shared_data_gb: float


def deltas(snapshots, hours):
    """snapshots: {hour index: {user: (exec ms, blocks read, wal bytes, stats_reset)}}."""
    taken = sorted(snapshots)
    users = snapshots[taken[0]]
    out = {u: {"ms": [0.0] * hours, "reads": [0.0] * hours, "wal": [0.0] * hours} for u in users}
    marked = set()
    for before, after in zip(taken, taken[1:], strict=False):
        span = after - before
        if span > 1:
            marked.update(range(before, after))
        for user in users:
            old, new = snapshots[before][user], snapshots[after][user]
            was_reset = new[3] != old[3]
            for key, i in (("ms", 0), ("reads", 1), ("wal", 2)):
                grown = new[i] if was_reset else new[i] - old[i]
                for h in range(before, after):
                    out[user][key][h] = grown / span
    return out, marked


def processors(hours, server):
    """The statements say whose share it is, the server says how much there was."""
    out = {u: [0.0] * len(server) for u in hours}
    for h, total in enumerate(server):
        statement_ms = sum(s["ms"][h] for s in hours.values())
        if statement_ms:
            for user, series in hours.items():
                out[user][h] = total * series["ms"][h] / statement_ms
    return out


def load(folder):
    folder = Path(folder)
    info = json.loads((folder / "clients.json").read_text())
    with (folder / "server.csv").open() as f:
        server = [float(row["busy_processors"]) for row in csv.DictReader(f)]
    snapshots = {}
    start = None
    with (folder / "snapshots.csv").open() as f:
        for row in csv.DictReader(f):
            when = datetime.strptime(row["snapshot_utc"], "%Y-%m-%dT%H:%M:%SZ")
            start = start or when
            index = round((when - start).total_seconds() / 3600)
            snapshots.setdefault(index, {})[row["usename"]] = (
                float(row["total_exec_time"]), int(row["shared_blks_read"]), int(row["wal_bytes"]), row["stats_reset"])
    hours, marked = deltas(snapshots, len(server))
    cpu = processors(hours, server)
    use = {u: {"cpu": cpu[u], "reads": s["reads"], "writes": [w / 4096 for w in s["wal"]]} for u, s in hours.items()}
    return Platform(info["clients"], use, server, marked, info["nobody_user"], info["nobody_memory_gib"],
                    info["shared_data_gb"])
