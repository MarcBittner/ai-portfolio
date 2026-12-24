"""The insurer, the bank, the language model, the text sender and the places service: five small local servers.

Each has a "slow" switch with an end time. When the time is over, everybody who still waits gets an answer,
also when the process that turned the switch has died.
"""

import asyncio
import json
import socket
import time

from .wire import response, serve

USUAL = {"insurer": 0.02, "bank": 0.04, "writer": 0.06, "texts": 0.02, "places": 0.02}
ANSWERS = {
    "insurer": {"reference": "R-1"}, "bank": {"receipt": "B-1"}, "writer": {"draft": "invented text"},
    "texts": {"queued": True}, "places": {"cities": [1, 2, 3, 4]},
}


class Outside:
    def __init__(self) -> None:
        self.slow: dict[str, tuple[float, float]] = {}
        self.changed = asyncio.Event()

    async def answer(self, name: str, method: str, path: str, message: bytes, body: bytes) -> bytes:
        if path == "/_slow":
            order = json.loads(body)
            self.slow = {}
            if order["seconds"] > 0:
                self.slow[order["name"]] = time.monotonic() + order["seconds"], order["delay"]
            self.changed.set()
            self.changed = asyncio.Event()
            return response(200, b"{}")
        await asyncio.sleep(USUAL[name])
        started = time.monotonic()
        while name in self.slow:
            until, delay = self.slow[name]
            left = min(until, started + delay) - time.monotonic()
            if left <= 0:
                break
            try:
                await asyncio.wait_for(self.changed.wait(), left)
            except TimeoutError:
                break
        return response(200, json.dumps(ANSWERS[name]).encode())


async def main(sockets: dict[str, socket.socket]) -> None:
    outside = Outside()
    for name, sock in sockets.items():
        async def handler(method, path, message, body, name=name):
            return await outside.answer(name, method, path, message, body)
        await serve(sock, handler)
    await asyncio.Event().wait()
