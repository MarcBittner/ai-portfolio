"""The stand-in cloud: it makes machines, disks and node processes when asked over NATS.

Like a real provider it cannot tell a repeated request from a new one unless the request carries a key.
Faults are injected here, so the workers meet them the way they would meet a real one: an error, or silence.
"""

import asyncio
import contextlib
import json
import subprocess
import sys
import time
from pathlib import Path

import nats

from nodeorder.catalog import NETWORKS, STEP_SECONDS

NODE = Path(__file__).with_name("node.py")
LIFETIME = 180
MAX_NODES = 24


class Cloud:
    def __init__(self, speed: float):
        self.speed = speed
        self.machines: list[dict] = []
        self.nodes: list[dict] = []
        self.keys: dict[str, dict] = {}
        self.struck: dict[str, int] = {}

    async def handle(self, req: dict) -> dict | None:
        """The reply, or None to send no reply at all."""
        op, order, key = req["op"], req["order"], req.get("key")
        if op in ("height", "list", "remove", "forget"):
            return await getattr(self, op)(req)
        fault, strikes = req.get("fault"), self.struck.get(order, 0) < req.get("times", 1)
        if key and key in self.keys:
            result = self.keys[key] | {"repeat": True}
        else:
            await asyncio.sleep(STEP_SECONDS[op] * self.speed)
            # A second request with the same key may have finished while this one was working.
            if key and key in self.keys:
                result = self.keys[key] | {"repeat": True}
            elif fault == op and strikes:
                self.struck[order] = self.struck.get(order, 0) + 1
                return {"error": {"disk": "the disk could not be made", "start": "the node did not start"}[op]}
            else:
                result = await getattr(self, op)(req)
                if key and "error" not in result:
                    self.keys[key] = result
        if op == "start" and fault == "answer" and strikes:
            self.struck[order] = self.struck.get(order, 0) + 1
            return None
        return result

    async def reserve(self, req):
        self.machines.append({"order": req["order"], "id": len(self.machines) + 1})
        return {"machine": self.machines[-1]["id"]}

    async def disk(self, req):
        return {"disk": "made"}

    async def start(self, req):
        running = [n for n in self.nodes if n["process"].poll() is None]
        for old in running[: max(0, len(running) - MAX_NODES + 1)]:
            stop(old)
        tip = NETWORKS[req["network"]][1]
        process = subprocess.Popen(
            [sys.executable, "-I", "-S", str(NODE), str(tip), str(STEP_SECONDS["catchup"] * self.speed), str(LIFETIME)],
            stdout=subprocess.PIPE,
        )
        port = int(await asyncio.to_thread(process.stdout.readline))
        process.stdout.close()
        self.nodes.append({"order": req["order"], "port": port, "process": process, "tip": tip, "at": time.time()})
        return {"port": port}

    async def check(self, req):
        height = await self.height(req)
        if height.get("height", -1) < height.get("tip", 0):
            return {"error": "the node is behind"}
        return height

    async def address(self, req):
        return {"address": f"127.0.0.1:{req['port']}"}

    async def height(self, req):
        for node in self.nodes:
            if node["order"] == req["order"] and node["port"] == req["port"] and node["process"].poll() is None:
                reader, writer = await asyncio.open_connection("127.0.0.1", node["port"])
                height = int(await reader.readline())
                writer.close()
                return {"height": height, "tip": node["tip"]}
        return {"error": "there is no such node"}

    async def list(self, req):
        mine = [n for n in self.nodes if n["order"] == req["order"]]
        return {"nodes": [{"port": n["port"], "running": n["process"].poll() is None} for n in mine]}

    async def remove(self, req):
        """With a key, everything made for the order can be found. Without, only what the caller was told about."""
        for node in self.nodes:
            if node["order"] == req["order"] and (req["by_key"] or node["port"] == req.get("port")):
                stop(node)
                node["removed"] = True
        self.nodes = [n for n in self.nodes if not n.get("removed")]
        return {}

    async def forget(self, req):
        await self.remove(req | {"by_key": True})
        self.keys = {k: v for k, v in self.keys.items() if not k.startswith(req["order"] + ":")}
        self.machines = [m for m in self.machines if m["order"] != req["order"]]
        self.struck.pop(req["order"], None)
        return {}


def stop(node: dict) -> None:
    node["process"].kill()
    node["process"].wait()


async def main(url: str, speed: float) -> None:
    cloud = Cloud(speed)
    nc = await nats.connect(url)
    tasks: set[asyncio.Task] = set()

    async def answer(msg):
        reply = await cloud.handle(json.loads(msg.data))
        if reply is not None:
            await msg.respond(json.dumps(reply).encode())

    async def on_request(msg):
        task = asyncio.create_task(answer(msg))
        tasks.add(task)
        task.add_done_callback(tasks.discard)

    await nc.subscribe("cloud", cb=on_request)
    print("ready", flush=True)
    try:
        await asyncio.Event().wait()
    finally:
        for node in cloud.nodes:
            stop(node)


if __name__ == "__main__":
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(main(sys.argv[1], float(sys.argv[2])))
