"""Ten small HTTP servers on loopback: the old gateway, two new gateways, the load balancer and six partners.

Each has its own loopback address, so a partner sees who called and can refuse an address. Threads in one
process: "stopped" means the port is really closed.
"""

from __future__ import annotations

import http.client
import itertools
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from . import data

LISTENER = "/PSIGW/PeopleSoftListeningConnector"
PROTECTED = "old"
GATEWAY_IPS = {"old": "127.0.0.11", "new1": "127.0.0.21", "new2": "127.0.0.22"}
HOSTS = {"old": data.OLD_HOST, "new1": data.NEW1_HOST, "new2": data.NEW2_HOST, "shared": data.SHARED_HOST}
IPS = GATEWAY_IPS | {"shared": "127.0.0.30"} | {node: f"127.0.0.{41 + i}" for i, (node, *_) in enumerate(data.PARTNERS)}
LEASE_SECONDS = 6.0


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request, client_address):
        pass  # a caller that gave up leaves a broken pipe behind


def _call(ip, port, method, path, headers, source, timeout):
    conn = http.client.HTTPConnection(ip, port, timeout=timeout, source_address=(source, 0))
    try:
        conn.request(method, path, body=b"" if method == "POST" else None, headers=headers)
        response = conn.getresponse()
        return response.status, response.read().decode()
    finally:
        conn.close()


class Farm:
    def __init__(self, folder: Path):
        self.logs = Path(folder) / "logs"
        self.logs.mkdir(parents=True, exist_ok=True)
        self.delay: dict[str, float] = {}
        self.refuses_new: set[str] = set()
        self.servers: dict[str, _Server] = {}
        self._ports: dict[str, int] = {}
        self._timers: dict[str, threading.Timer] = {}
        self._turn = itertools.count()
        self._state = threading.RLock()
        self._write = threading.Lock()
        for name in IPS:
            self._listen(name)
        self.clear_logs()
        self.hosts_file = Path(folder) / "hosts.txt"
        lines = [f"{self.host(name)} {IPS[name]} {self._ports[name]}" for name in IPS]
        self.hosts_file.write_text("\n".join(lines) + "\n")
        self.control = _Server(("127.0.0.1", 0), self._handler("control"))
        self._serve(self.control)

    # addresses
    def host(self, name):
        if name in HOSTS:
            return HOSTS[name]
        return next(host for node, _, _, host in data.PARTNERS if node == name)

    def ip(self, name):
        return IPS[name]

    def port(self, name):
        return self._ports[name]

    def address(self, name):
        return f"{IPS[name]}:{self._ports[name]}"

    @property
    def control_url(self):
        return f"http://127.0.0.1:{self.control.server_address[1]}"

    # logs
    def log(self, name, line):
        with self._write, (self.logs / f"{name}.log").open("a") as f:
            f.write(line + "\n")

    def log_text(self, name):
        return (self.logs / f"{name}.log").read_text()

    def clear_logs(self):
        with self._write:
            for name in IPS:
                (self.logs / f"{name}.log").write_text("")

    # life
    def _serve(self, server):
        threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()

    def _listen(self, name):
        server = _Server((IPS[name], self._ports.get(name, 0)), self._handler(name))
        self._ports[name] = server.server_address[1]
        self.servers[name] = server
        self._serve(server)

    def listening(self, name):
        return name in self.servers

    def stop(self, name, lease=LEASE_SECONDS):
        """Stops a new gateway. It comes back after `lease` seconds even if nobody asks."""
        if name not in ("new1", "new2"):
            raise PermissionError(f"{name} is never stopped by this check")
        with self._state:
            server = self.servers.pop(name, None)
            if server:
                server.shutdown()
                server.server_close()
                timer = threading.Timer(lease, self.start, [name])
                timer.daemon = True
                self._timers[name] = timer
                timer.start()

    def start(self, name):
        with self._state:
            timer = self._timers.pop(name, None)
            if timer:
                timer.cancel()
            if name not in self.servers:
                self._listen(name)

    def restore(self):
        for name in ("new1", "new2"):
            self.start(name)

    def close(self):
        with self._state:
            for timer in self._timers.values():
                timer.cancel()
            for server in [*self.servers.values(), self.control]:
                server.shutdown()
                server.server_close()
            self.servers.clear()

    # behaviour
    def _forward(self, name, headers, source):
        return _call(IPS[name], self._ports[name], "POST", LISTENER, headers, source, 10)

    def _healthy(self, name):
        try:
            return _call(IPS[name], self._ports[name], "GET", "/health", {}, IPS["shared"], 0.3)[0] == 200
        except OSError:
            return False

    def _pass_on(self, headers):
        """A load balancer: ask each new gateway for its health, leave out one that is down."""
        up = [name for name in ("new1", "new2") if self._healthy(name)]
        if not up:
            return 503, "No answer"
        return self._forward(up[next(self._turn) % len(up)], headers, IPS["shared"])

    def _gateway(self, name, headers):
        number, target = headers["X-Message-Number"], urlsplit(headers["X-Target"])
        self.log(name, f"msg={number} type={headers['X-Type']} to={headers['X-Node']}")
        node = next((n for n, _, _, host in data.PARTNERS if host == target.hostname), None)
        if node is None:
            return 502, "No answer"
        try:
            return _call(IPS[node], self._ports[node], "POST", target.path, headers, IPS[name], 10)
        except OSError:
            return 503, "No answer"

    def _partner(self, node, headers, caller):
        number = headers["X-Message-Number"]
        allowed = {GATEWAY_IPS["old"]}
        if node not in self.refuses_new:
            allowed |= {GATEWAY_IPS["new1"], GATEWAY_IPS["new2"]}
        if caller not in allowed:
            self.log(node, f"msg={number} refused from={caller}")
            return 403, "Refused"
        self.log(node, f"msg={number} received type={headers['X-Type']} from={caller}")
        if self.delay.get(node):
            threading.Event().wait(self.delay[node])
        return 200, "Success"

    def _handler(self, name):
        farm = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _answer(self, status, text):
                self.send_response(status)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(text.encode())))
                self.end_headers()
                self.wfile.write(text.encode())

            def do_GET(self):
                self._answer(200 if self.path == "/health" else 404, "ok")

            def do_POST(self):
                if name == "control":
                    action, _, server = self.path.strip("/").partition("/")
                    if server not in ("new1", "new2") or action not in ("stop", "start"):
                        return self._answer(403, "Refused")
                    getattr(farm, action)(server)
                    return self._answer(200, "Success")
                try:
                    if name == "shared":
                        answer = farm._pass_on(dict(self.headers))
                    elif name in GATEWAY_IPS:
                        answer = farm._gateway(name, self.headers)
                    else:
                        answer = farm._partner(name, self.headers, self.client_address[0])
                except (OSError, KeyError):
                    answer = 503, "No answer"
                self._answer(*answer)

        return Handler
