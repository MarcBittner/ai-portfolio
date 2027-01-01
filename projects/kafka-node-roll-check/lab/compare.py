"""Forecasts the roll without the gate from the restarts seen in the roll with it.

That is what a user does: read stop, start and catch-up speed off a normal restart, then ask about the next roll.
PYTHONPATH=src python lab/compare.py docs/lab-gate.json docs/lab-ready.json
"""
import json
import sys
from pathlib import Path

from noderoll.model import Broker, Cluster, Group, Params, Partition, Pdb
from noderoll.roll import Result, simulate


def speeds(run: dict) -> dict:
    """Mean stop and start time, and the catch-up speed: backlog over catch-up time, plus the new data."""
    b, w = run["brokers"], run["write_mbps"]
    stop = sum(x["stopped"] - x["evicted"] for x in b) / len(b)
    start = sum(x["ready"] - x["stopped"] for x in b) / len(b)
    backlog = sum((x["ready"] - x["evicted"]) * w for x in b)
    return {"stop_s": stop, "start_s": start, "catchup_mbps": w + backlog / sum(x["in_sync"] - x["ready"] for x in b)}


def forecast(run: dict, speed: dict) -> Result:
    ids = sorted(b["id"] for b in run["brokers"])
    cluster = Cluster(
        [Broker(i, f"kafka-{i}", f"node-{i}", f"g{i}", str(i), ("kafka",)) for i in ids],
        [Partition("events", p, tuple(ids), tuple(ids), 2) for p in range(run["partitions"])],
        [Group(f"g{i}", f"g{i}") for i in ids], [Pdb("kafka", "maxUnavailable", 1)], {"events": run["write_mbps"]})
    levers = frozenset(["wait_isr"] if run["mode"] == "gate" else [])
    return simulate(cluster, Params(settle_s=run["settle_s"], **speed), levers, tuple(f"node-{b['id']}" for b in run["brokers"]))


if __name__ == "__main__":
    gate, ready = (json.loads(Path(p).read_text()) for p in sys.argv[1:3])
    speed = speeds(gate)
    print("speeds", {k: round(v, 1) for k, v in speed.items()})
    for run in (gate, ready):
        r = forecast(run, speed)
        print(f"{run['mode']:6} refusing: measured {run['any_partition_refusing_s']} s, forecast {r.topics['events'].refused_s:.1f} s"
              f" | all in sync: measured {run['in_sync_at_s']} s, forecast {r.in_sync_at:.1f} s | {run['write_errors']}")
