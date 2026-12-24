"""The path router in front of the workers, in both layouts. It does what a load balancer does with path rules:
the first part of the path picks a slice, and the processes of a slice take turns."""

import asyncio
import json
import socket

from .wire import NotSent, Target, response, serve


class Router:
    def __init__(self) -> None:
        self.targets: dict[int, Target] = {}
        self.busy: dict[int, int] = {}
        self.table: dict[str, list[int]] = {}
        self.turn: dict[str, int] = {}

    def set_table(self, table: dict[str, list[int]]) -> None:
        """Area to ports. Requests that are under way stay where they are."""
        self.table = table
        used = {port for ports in table.values() for port in ports}
        for port in used - self.targets.keys():
            self.targets[port] = Target(port)
            self.busy[port] = 0
        for port in [p for p in self.targets if p not in used and not self.busy[p]]:
            self.targets.pop(port).close()
            self.busy.pop(port)

    async def forward(self, path: str, message: bytes) -> bytes:
        area = path[1:].split("/", 1)[0].split("?", 1)[0]
        ports = self.table.get(area)
        if not ports:
            return response(404, b'{"detail":"no slice for this path"}')
        key = ",".join(map(str, ports))
        for _ in ports:
            turn = self.turn[key] = self.turn.get(key, 0) + 1
            port = ports[turn % len(ports)]
            target = self.targets[port]
            self.busy[port] += 1
            try:
                _, head, body = await target.send(message)
                return head + body
            except NotSent:
                continue
            except (ConnectionError, OSError):
                return response(424, b'{"detail":"the process closed the connection"}')
            finally:
                self.busy[port] -= 1
        return response(424, b'{"detail":"no process of this slice answers"}')

    async def handle(self, method: str, path: str, message: bytes, body: bytes) -> bytes:
        if path == "/_table":
            if method == "POST":
                self.set_table(json.loads(body))
            return response(200, json.dumps({"table": self.table, "busy": self.busy}).encode())
        return await self.forward(path, message)


async def main(sock: socket.socket) -> None:
    router = Router()
    await serve(sock, router.handle)
    await asyncio.Event().wait()
