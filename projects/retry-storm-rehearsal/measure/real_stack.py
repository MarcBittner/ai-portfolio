"""Plays the sample failure on a real Envoy and a real gunicorn, and writes what happened.

python measure/real_stack.py ENVOY_BINARY OUTPUT.json [--capped]

The sample is scaled down by 32: one gunicorn worker for 32 slots, a backlog of 256 for 8192, 8.75 requests a
second for 280. Times are not scaled. Envoy has two listeners in a row, the edge and the mesh, with the retry
policies of the sample. The client is a Python loop with the sample's SDK settings.
"""

import argparse
import asyncio
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from retrystorm.engine import BUCKET, WARMUP
from retrystorm.manifests import Facts, parse, sample

SCALE = 32


def envoy_config(hops, pool, ports, cap):
    edge_port, mesh_port, app_port, admin_port = ports

    def listener(name, port, hop, cluster, retry_on):
        policy = {"num_retries": hop.tries - 1, "retry_on": retry_on, "per_try_timeout": f"{hop.per_try}s"}
        route = {"cluster": cluster, "timeout": f"{hop.timeout or 0}s", "retry_policy": policy}
        manager = {
            "@type": "type.googleapis.com/envoy.extensions.filters.network.http_connection_manager.v3"
            ".HttpConnectionManager",
            "stat_prefix": name,
            "route_config": {
                "virtual_hosts": [{"name": name, "domains": ["*"], "routes": [{"match": {"prefix": "/"}, "route": route}]}]
            },
            "http_filters": [
                {
                    "name": "router",
                    "typed_config": {"@type": "type.googleapis.com/envoy.extensions.filters.http.router.v3.Router"},
                }
            ],
        }
        filters = [{"name": "http", "typed_config": manager}]
        return {"name": name, "address": address(port), "filter_chains": [{"filters": filters}]}

    def address(port):
        return {"socket_address": {"address": "127.0.0.1", "port_value": port}}

    def cluster(name, port, limits):
        big = 1_000_000
        limits = {"max_connections": big, "max_pending_requests": big, "max_requests": big, "max_retries": big, **limits}
        ends = [{"endpoint": {"address": address(port)}}]
        return {
            "name": name,
            "type": "STATIC",
            "connect_timeout": "10s",
            "circuit_breakers": {"thresholds": [limits]},
            "load_assignment": {"cluster_name": name, "endpoints": [{"lb_endpoints": ends}]},
        }

    limits = {"max_connections": cap[0], "max_pending_requests": cap[1]} if cap else {}
    return {
        "admin": {"address": address(admin_port)},
        "static_resources": {
            "listeners": [
                listener("edge", edge_port, hops[0], "mesh", "5xx,reset"),
                listener("mesh", mesh_port, hops[1], "app", "gateway-error,connect-failure,reset"),
            ],
            "clusters": [cluster("mesh", mesh_port, {}), cluster("app", app_port, limits)],
        },
    }


async def ask(port):
    reader, writer = await asyncio.open_connection("127.0.0.1", port)
    try:
        writer.write(b"GET / HTTP/1.1\r\nHost: x\r\nConnection: close\r\n\r\n")
        await writer.drain()
        return b" 200 " in await reader.readline()
    finally:
        writer.close()


async def one(port, client, start, within, log):
    began = time.time()
    good = False
    for n in range(client.tries):
        try:
            good = await asyncio.wait_for(ask(port), client.timeout)
        except (TimeoutError, OSError):
            good = False
        if good:
            break
        if n + 1 < client.tries:
            await asyncio.sleep(client.backoff * 2**n)
    log.append((began - start, good and time.time() - began <= within))


async def load(system, port, control, slow_s, after, start):
    log, tasks = [], set()
    end = WARMUP + slow_s + after
    changes = [(WARMUP, "4"), (WARMUP + slow_s, "1")]
    n = 0
    while (due := n * SCALE / system.rate) < end:
        await asyncio.sleep(max(0, start + due - time.time()))
        if changes and due >= changes[0][0]:
            Path(control).write_text(changes.pop(0)[1])
        task = asyncio.create_task(one(port, system.client, start, system.good_within, log))
        tasks.add(task)
        task.add_done_callback(tasks.discard)
        n += 1
    await asyncio.sleep(system.good_within + 1)
    open_since = n - len(log)
    for t in tasks:
        t.cancel()
    return n, open_since, log


def main():
    args = argparse.ArgumentParser()
    args.add_argument("envoy")
    args.add_argument("out")
    args.add_argument("--capped", action="store_true")
    args.add_argument("--slow", type=float, default=45)
    args.add_argument("--after", type=float, default=120)
    args.add_argument("--base-port", type=int, default=18080)
    a = args.parse_args()
    system = parse(sample(), Facts()).system
    cap = (2, 1) if a.capped else None
    ports = [a.base_port + i for i in range(4)]
    with tempfile.TemporaryDirectory() as tmp:
        control, served, config = f"{tmp}/factor", f"{tmp}/served", f"{tmp}/envoy.json"
        Path(control).write_text("1")
        Path(served).write_text("")
        Path(config).write_text(json.dumps(envoy_config(system.hops, system.pool, ports, cap)))
        env = {**os.environ, "CONTROL": control, "SERVED": served}
        backlog = system.pool.pods * system.pool.backlog_per_pod // SCALE
        unicorn = [sys.executable, "-m", "gunicorn", "-w", "1", "--backlog", str(backlog), "--timeout", "0"]
        here = Path(__file__).parent
        procs = [
            subprocess.Popen([*unicorn, "-b", f"127.0.0.1:{ports[2]}", "slow_app:app"], env=env, cwd=here),
            subprocess.Popen([a.envoy, "-c", config, "--log-level", "error", "--base-id", str(a.base_port)]),
        ]
        try:
            time.sleep(4)
            start = time.time()
            n, unanswered, log = asyncio.run(load(system, ports[0], control, a.slow, a.after, start))
            calls = [float(x) - start for x in Path(served).read_text().split()]
        finally:
            for p in procs:
                p.terminate()
            for p in procs:
                p.wait()
    size = int((WARMUP + a.slow + a.after) / BUCKET)
    rows = []
    for b in range(size):
        arrived = sum(1 for i in range(n) if b == int(i * SCALE / system.rate // BUCKET))
        good = sum(1 for t, ok in log if ok and int(round(t * system.rate / SCALE) * SCALE / system.rate // BUCKET) == b)
        worked = sum(1 for t in calls if int(t // BUCKET) == b)
        rows.append({"start": b * BUCKET, "arrived": arrived, "good": good, "worked": worked})
    out = {"capped": a.capped, "cap": cap, "scale": SCALE, "sent": n, "open_at_end": unanswered, "buckets": rows}
    Path(a.out).write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
