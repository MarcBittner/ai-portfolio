"""A worker: takes one step off the queue, asks the cloud to do it, saves, passes the order on.

It may be killed between any two lines. The queue delivers an unacknowledged step again, the note in
the store skips what was already saved, and the order key lets the cloud recognise a repeated request.
"""

import asyncio
import json
import os
import signal
import sys
from pathlib import Path

import nats
from nats.errors import TimeoutError as NatsTimeout

from nodeorder.catalog import STEPS, TRIES
from nodeorder.store import Store, note

NAMES = [s for s, _ in STEPS]
LABELS = dict(STEPS)


class Worker:
    def __init__(self, nc, store: Store, speed: float):
        self.nc, self.js, self.store, self.speed = nc, nc.jetstream(), store, speed

    async def ask(self, order: dict, op: str, **more) -> dict:
        key = f"{order['id']}:{op}" if order["key"] else None
        body = {"op": op, "order": order["id"], "key": key, "network": order["network"], "fault": order["fault"],
                "times": order["times"], "port": order.get("port"), **more}
        # How long a worker waits for an answer before it assumes the step failed.
        reply = await self.nc.request("cloud", json.dumps(body).encode(), timeout=0.5 + 2.5 * self.speed)
        return json.loads(reply.data)

    async def work(self, order: dict, step: str) -> dict:
        if step == "catchup":
            while True:
                reply = await self.ask(order, "height")
                if "error" in reply or reply["height"] >= reply["tip"]:
                    return reply
                await asyncio.sleep(0.3 * self.speed)
        return await self.ask(order, step)

    def die(self, order: dict, step: str, moment: str) -> None:
        """Only tests ask for this: the worker kills itself, once, at an exact point."""
        if order.get("die") == f"{step}:{moment}" and not order["kills"]:
            self.store.change(order["id"], lambda o: o.update(kills=1))
            os.kill(os.getpid(), signal.SIGKILL)

    async def publish(self, order_id: str, step: str, msg_id: str | None = None) -> None:
        data = json.dumps({"order": order_id, "step": step}).encode()
        await self.js.publish(f"steps.{step}", data, headers={"Nats-Msg-Id": msg_id or f"{order_id}:{step}"})

    async def pass_on(self, order_id: str, step: str) -> None:
        if step != NAMES[-1]:
            await self.publish(order_id, NAMES[NAMES.index(step) + 1])

    async def handle(self, msg) -> None:
        body = json.loads(msg.data)
        order_id, step = body["order"], body["step"]
        order = self.store.get(order_id)
        if not order or order["status"] != "running":
            if order and self.store.was_handled(order_id, step):
                self.store.change(order_id, lambda o: note(o, f"“{LABELS[step]}” arrived again: already handled, "
                                                              "skipped."))
            return await msg.ack()
        if self.store.was_handled(order_id, step):
            self.store.change(order_id, lambda o: note(o, f"“{LABELS[step]}” arrived again: already handled, skipped."))
            # The worker that saved it may have died before it finished the job.
            if step == NAMES[-1]:
                await self.finish(order_id, "ready")
            await self.pass_on(order_id, step)
            return await msg.ack()
        if order["failures"].get(step, 0) >= TRIES:
            return await self.give_up(msg, order)

        self.store.change(order_id, lambda o: o["state"].update({step: "working"}))
        self.die(order, step, "before")
        try:
            reply = await self.work(order, step)
        except NatsTimeout:
            reply = {"error": "no answer came back"}
        if "error" in reply:
            return await self.failed(msg, order_id, step, reply["error"])
        self.die(order, step, "after")

        def save(o):
            o["state"][step] = "done"
            if reply.get("repeat"):
                note(o, f"{LABELS[step]}: the cloud knew the key and returned what it had already made.")
            else:
                note(o, f"{LABELS[step]}: done.")
            if step == "start":
                o["port"] = reply["port"]
            if step == "address":
                o["address"] = reply["address"]

        self.store.change(order_id, save, handled=step)
        self.die(order, step, "saved")
        if step == NAMES[-1]:
            await self.finish(order_id, "ready")
        await self.pass_on(order_id, step)
        await msg.ack()

    async def failed(self, msg, order_id: str, step: str, why: str) -> None:
        def count(o):
            o["failures"][step] = o["failures"].get(step, 0) + 1
            o["state"][step] = "failed"
            more = "Trying again." if o["failures"][step] < TRIES else "Giving up."
            note(o, f"{LABELS[step]}: {why}. {more}")
            if o["failures"][step] == 1:
                note(o, "This is taking a little longer. We are trying again, you do not need to order again.", True)

        order = self.store.change(order_id, count)
        if not order:
            return await msg.ack()
        if order["failures"][step] < TRIES:
            return await msg.nak(delay=0.6 * self.speed)
        self.die(order, step, "giving-up")
        await self.give_up(msg, order)

    async def give_up(self, msg, order: dict) -> None:
        await self.ask(order, "remove", by_key=order["key"])
        await self.finish(order["id"], "failed")
        await msg.ack()

    async def finish(self, order_id: str, status: str) -> None:
        order = self.store.get(order_id)
        nodes = (await self.ask(order, "list"))["nodes"]

        def close(o):
            if o["status"] != "running":
                return
            o["status"] = status
            o["nodes"] = [{"port": n["port"], "running": n["running"], "known": n["port"] == o.get("port")}
                          for n in nodes]
            if status == "ready":
                note(o, f"Your node is ready at {o['address']}.", True)
            elif order["key"]:
                note(o, "We could not set up your node. Nothing was left running and you pay nothing. "
                        "Please order again.", True)
            else:
                note(o, "We could not set up your node. Please order again.", True)
            o["seconds"] = o["customer"][-1]["t"]

        self.store.change(order_id, close)


async def main(url: str, database: str, speed: float) -> None:
    nc = await nats.connect(url)
    worker = Worker(nc, Store(Path(database)), speed)
    queue = await worker.js.pull_subscribe("steps.*", durable="workers", stream="STEPS")
    free = asyncio.Semaphore(6)
    tasks: set[asyncio.Task] = set()

    async def one(msg):
        try:
            await worker.handle(msg)
        except Exception as error:  # left unacknowledged, so the queue delivers it again
            print(f"step failed: {error!r}", file=sys.stderr, flush=True)
        finally:
            free.release()

    print("ready", flush=True)
    while True:
        await free.acquire()
        try:
            msg = (await queue.fetch(1, timeout=1))[0]
        except NatsTimeout:
            free.release()
            continue
        task = asyncio.create_task(one(msg))
        tasks.add(task)
        task.add_done_callback(tasks.discard)


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1], sys.argv[2], float(sys.argv[3])))
