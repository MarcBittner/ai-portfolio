"""Starts the queue, the stand-in cloud and the workers, restarts a worker that dies, and takes orders."""

import asyncio
import json
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import sysconfig
import time
from pathlib import Path

import nats
from nats.js.api import ConsumerConfig, RetentionPolicy, StreamConfig

from nodeorder.catalog import FAULTS, NETWORKS, SIZES, STEPS, TRIES
from nodeorder.store import Store, note


def nats_server() -> str:
    return shutil.which("nats-server") or str(Path(sysconfig.get_path("scripts")) / "nats-server")


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Stack:
    def __init__(self, folder: Path, speed: float = 1.0, ack_wait: float = 6.0, workers: int = 2):
        self.folder, self.speed, self.ack_wait, self.count = Path(folder), speed, ack_wait, workers
        self.processes: dict[str, subprocess.Popen] = {}

    async def __aenter__(self):
        await self.start()
        return self

    async def __aexit__(self, *_):
        await self.stop()

    async def start(self) -> None:
        # A throwaway database and queue: empty the folder so a restart begins clean.
        shutil.rmtree(self.folder / "run", ignore_errors=True)
        run = self.folder / "run"
        run.mkdir(parents=True)
        port = free_port()
        self.url = f"nats://127.0.0.1:{port}"
        self.database = run / "orders.db"
        self.store = Store(self.database)
        self.processes["queue"] = subprocess.Popen(
            [nats_server(), "-js", "-a", "127.0.0.1", "-p", str(port), "-sd", str(run / "queue")],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        self.nc = await self.connect()
        self.js = self.nc.jetstream()
        await self.js.add_stream(StreamConfig(name="STEPS", subjects=["steps.*"], retention=RetentionPolicy.WORK_QUEUE))
        await self.js.add_consumer("STEPS", ConsumerConfig(durable_name="workers", ack_policy="explicit",
                                                          ack_wait=self.ack_wait, max_deliver=-1))
        await self.spawn("cloud", "nodeorder.cloud", self.url, str(self.speed))
        for n in range(self.count):
            await self.spawn_worker(n)
        self.watcher = asyncio.create_task(self.watch())

    async def connect(self):
        async def quiet(_):
            pass

        for _ in range(100):
            try:
                return await nats.connect(self.url, error_cb=quiet, max_reconnect_attempts=2)
            except OSError:
                await asyncio.sleep(0.1)
        raise RuntimeError("the queue did not start")

    async def spawn(self, name: str, module: str, *args: str) -> None:
        process = subprocess.Popen([sys.executable, "-m", module, *args], stdout=subprocess.PIPE)
        self.processes[name] = process
        line = await asyncio.wait_for(asyncio.to_thread(process.stdout.readline), 20)
        if line.strip() != b"ready":
            raise RuntimeError(f"{name} did not start")

    async def spawn_worker(self, n: int) -> None:
        await self.spawn(f"worker{n}", "nodeorder.worker", self.url, str(self.database), str(self.speed))

    async def watch(self) -> None:
        while True:
            await asyncio.sleep(0.1)
            for n in range(self.count):
                died = self.processes[f"worker{n}"].poll()
                if died is not None:
                    self.processes[f"worker{n}"].stdout.close()
                    print(f"worker {n} stopped ({died}), starting another", file=sys.stderr)
                    await self.spawn_worker(n)

    async def stop(self) -> None:
        self.watcher.cancel()
        await self.nc.close()
        # The cloud first, and politely, so it can stop its node processes. The queue last.
        for name in sorted(self.processes, key=lambda n: (n != "cloud", n == "queue")):
            process = self.processes[name]
            process.send_signal(signal.SIGINT if name == "cloud" else signal.SIGKILL)
            try:
                process.wait(5)
            except subprocess.TimeoutExpired:
                process.kill()

    def healthy(self) -> bool:
        return self.nc.is_connected and all(p.poll() is None for p in self.processes.values())

    def running(self) -> int:
        return sum(o["status"] == "running" for o in self.store.all())

    async def place(
        self, network: str, size: str, fault: str, key: bool, times: int = 1, die: str | None = None
    ) -> str:
        assert network in NETWORKS and size in SIZES and fault in FAULTS
        order_id = secrets.token_hex(12)
        order = {"id": order_id, "network": network, "size": size, "fault": fault, "key": key, "times": times,
                 "die": die, "kills": 0, "status": "running", "placed": time.time(), "failures": {},
                 "state": {}, "log": [], "customer": [], "nodes": [], "seconds": None}
        note(order, "We have your order and are setting up your node.", True)
        self.store.add(order)
        await self.send_again(order_id, STEPS[0][0], f"{order_id}:{STEPS[0][0]}")
        return order_id

    async def send_again(self, order_id: str, step: str, msg_id: str | None = None) -> None:
        data = json.dumps({"order": order_id, "step": step}).encode()
        headers = {"Nats-Msg-Id": msg_id or secrets.token_hex(8)}
        await self.js.publish(f"steps.{step}", data, headers=headers)

    async def view(self, order_id: str) -> dict | None:
        order = self.store.get(order_id)
        if not order:
            return None
        price = SIZES[order["size"]][1]
        nodes = order["nodes"]
        if order["status"] == "running":
            nodes = [{"port": n["port"], "running": n["running"], "known": n["port"] == order.get("port")}
                     for n in (await self.ask("list", order_id))["nodes"]]
        steps = [{"name": name, "label": label, "state": order["state"].get(name, "waiting"),
                  "failures": order["failures"].get(name, 0)} for name, label in STEPS]
        return {
            "id": order_id, "status": order["status"], "key": order["key"], "fault": order["fault"],
            "network": NETWORKS[order["network"]][0], "size": SIZES[order["size"]][0],
            "steps": steps, "log": order["log"], "customer": order["customer"], "seconds": order["seconds"],
            "retries": sum(min(f, TRIES - 1) for f in order["failures"].values()), "kills": order["kills"],
            "nodes": nodes, "node_count": len(nodes), "price": price, "monthly_cost": price * len(nodes),
        }

    async def finished(self, order_id: str, timeout: float = 60) -> dict:
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            view = await self.view(order_id)
            if view["status"] != "running":
                return view
            await asyncio.sleep(0.05)
        raise TimeoutError(f"the order did not finish: {await self.view(order_id)}")

    async def ask(self, op: str, order_id: str) -> dict:
        reply = await self.nc.request("cloud", json.dumps({"op": op, "order": order_id}).encode(), timeout=5)
        return json.loads(reply.data)

    async def live_nodes(self, order_id: str) -> int:
        return sum(n["running"] for n in (await self.ask("list", order_id))["nodes"])

    async def delete(self, order_id: str) -> None:
        self.store.delete(order_id)
        await self.ask("forget", order_id)
