"""A small load balancer of our own, the made-up traffic through it, and the log of every request."""

import asyncio
import random
import threading
import time
from urllib.parse import parse_qs, urlsplit

RATE = 160
REPORT_SHARE = 0.05
SLOW_MS = 250


class Balancer:
    def __init__(self, ports, alive):
        self.ports = ports
        self.alive = alive
        self.rotation = {}
        self.inflight = {name: 0 for name in ports}
        self.counts = {}
        self.log = []
        self.samples = []
        self.admin_port = None
        self._turn = 0
        self._tasks = set()
        self._traffic = False
        self._closed = False
        self._random = random.Random(1)
        self._ready = threading.Event()
        self._thread = threading.Thread(target=lambda: asyncio.run(self._main()), daemon=True)

    def start(self):
        self._thread.start()
        if not self._ready.wait(5):
            raise RuntimeError("balancer did not start")

    def close(self):
        self._closed = True
        self._thread.join(10)

    def traffic(self, on):
        self._traffic = on

    def now(self):
        return time.monotonic() - self._started

    def put_in(self, name, version):
        for outcome in ("ok", "failed"):
            self.counts.setdefault((name, version, outcome), 0)
        self.rotation[name] = version

    def take_out(self, name):
        self.rotation.pop(name, None)

    async def _main(self):
        self._started = time.monotonic()
        server = await asyncio.start_server(self._admin, "127.0.0.1", 0)
        self.admin_port = server.sockets[0].getsockname()[1]
        self._ready.set()
        sent, began, sampled = 0, None, 0.0
        async with server:
            while not self._closed:
                now = self.now()
                if self._traffic and now - sampled >= 0.1:
                    sampled = now
                    self.samples.append((now, len(self.rotation)))
                if self._traffic:
                    began = now if began is None else began
                    while sent < (now - began) * RATE:
                        sent += 1
                        self._spawn(self._send("report" if self._random.random() < REPORT_SHARE else "order"))
                await asyncio.sleep(0.005)
            if self._tasks:
                await asyncio.wait(self._tasks, timeout=8)

    def _spawn(self, coroutine):
        task = asyncio.create_task(coroutine)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    @property
    def open_requests(self):
        return len(self._tasks)

    async def _send(self, kind):
        start = self.now()
        names = sorted(self.rotation)
        if not names:
            self._record(start, "none", "none", kind, 503, "no server in the balancer")
            return
        self._turn += 1
        name = names[self._turn % len(names)]
        version = self.rotation[name]
        self.inflight[name] += 1
        try:
            status, body = await asyncio.wait_for(self._call(self.ports[name], kind), 6)
        except (OSError, asyncio.IncompleteReadError, ValueError, IndexError):
            status, body = 502, "connection lost"
        except TimeoutError:
            status, body = 504, "no answer in 6 s"
        finally:
            self.inflight[name] -= 1
        self._record(start, name, version, kind, status, body)

    async def _call(self, port, kind):
        reader, writer = await asyncio.open_connection("127.0.0.1", port)
        try:
            method = "GET" if kind == "report" else "POST"
            writer.write(f"{method} /{kind} HTTP/1.0\r\n\r\n".encode())
            await writer.drain()
            head, _, body = (await reader.read()).partition(b"\r\n\r\n")
            return int(head.split()[1]), body.decode()
        finally:
            writer.close()

    def _record(self, start, name, version, kind, status, body):
        failed = status >= 500
        key = (name, version, "failed" if failed else "ok")
        self.counts[key] = self.counts.get(key, 0) + 1
        self.log.append({
            "t": round(start, 3), "server": name, "version": version, "kind": kind, "status": status,
            "ms": round((self.now() - start) * 1000), "note": body if failed else "",
        })

    def metrics(self):
        lines = ["# TYPE lb_requests_total counter"]
        for (name, version, outcome), value in list(self.counts.items()):
            lines.append(f'lb_requests_total{{server="{name}",version="{version}",outcome="{outcome}"}} {value}')
        return "\n".join(lines) + "\n"

    async def _admin(self, reader, writer):
        """What the playbook and Prometheus talk to. Listens on 127.0.0.1 only."""
        request = (await reader.readline()).split()
        while (await reader.readline()).strip():
            pass
        url = urlsplit(request[1].decode())
        query = {k: v[0] for k, v in parse_qs(url.query).items()}
        name = query.get("server", "")
        body = ""
        if url.path == "/metrics":
            body = self.metrics()
        elif url.path == "/in" and name in self.ports:
            self.put_in(name, query["version"])
        elif url.path == "/out" and name in self.ports:
            self.take_out(name)
        elif url.path == "/state":
            lines = [f"{n} {int(n in self.rotation)} {self.inflight[n]}" for n in self.ports]
            body = "\n".join(lines)
        data = body.encode()
        writer.write(f"HTTP/1.0 200 OK\r\nContent-Type: text/plain\r\nContent-Length: {len(data)}\r\n\r\n".encode() + data)
        await writer.drain()
        writer.close()
