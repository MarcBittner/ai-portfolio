"""The order to switch, in the public form of AMWA NMOS IS-05 v1.1, over a real HTTP connection.

The receiver here is this demo's own. IS-05 switches by time and promises no frame.
"""

import http.client
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from jsonschema import Draft4Validator
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT4

SCHEMAS = Path(__file__).parent / "schemas"
RECEIVER_ID = "6f1d2c3e-8a4b-4c5d-9e6f-0a1b2c3d4e5f"
MAIN_SENDER = "1b9d6bcd-bbfd-4b2d-9b5d-ab8dfbbd4bed"
BACKUP_SENDER = "9c858901-8a57-4791-81fe-4c455b099bc9"
BASE = f"/x-nmos/connection/v1.1/single/receivers/{RECEIVER_ID}"

_registry = Registry().with_resources(
    (p.name, Resource(json.loads(p.read_text()), DRAFT4)) for p in SCHEMAS.glob("*.json")
)


def validate(body: dict, schema: str) -> None:
    Draft4Validator({"$ref": schema}, registry=_registry).validate(body)


def tai(ticks: int) -> str:
    sec, rest = divmod(ticks, 90_000)
    return f"{sec}:{rest * 100_000 // 9}"


def ticks_of(stamp: str) -> int:
    sec, nanos = map(int, stamp.split(":"))
    return sec * 90_000 + round(nanos * 9 / 100_000)


class Receiver:
    def __init__(self):
        off = {"mode": None, "requested_time": None, "activation_time": None}
        self.active = {
            "sender_id": MAIN_SENDER,
            "master_enable": True,
            "activation": dict(off),
            "transport_file": {"data": None, "type": None},
            "transport_params": [{"multicast_ip": "232.0.0.1", "interface_ip": "192.0.2.10",
                                  "destination_port": 5004, "rtp_enabled": True, "source_ip": None}],
        }
        self.staged = json.loads(json.dumps(self.active))

    def patch(self, body: dict) -> tuple[int, dict]:
        try:
            validate(body, "receiver-stage-schema.json")
        except Exception as error:
            return 400, {"code": 400, "error": str(error).splitlines()[0], "debug": None}
        activation = body.get("activation", {})
        when = activation.get("requested_time")
        if activation.get("mode") != "activate_scheduled_absolute" or not when:
            return 400, {"code": 400, "error": "this receiver takes scheduled absolute switches only",
                         "debug": None}
        self.staged["sender_id"] = body.get("sender_id", self.staged["sender_id"])
        self.staged["activation"] = {"mode": activation["mode"], "requested_time": when,
                                     "activation_time": when}
        return 202, self.staged

    def advance(self, now_ticks: int) -> None:
        due = self.staged["activation"]["requested_time"]
        if due and now_ticks >= ticks_of(due):
            self.active = json.loads(json.dumps(self.staged))
            self.staged["activation"] = {"mode": None, "requested_time": None, "activation_time": None}


def _handler(receiver: Receiver):
    class Handler(BaseHTTPRequestHandler):
        timeout = 5

        def _send(self, status: int, body: dict) -> None:
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_PATCH(self):
            if self.path != f"{BASE}/staged":
                return self._send(404, {"code": 404, "error": "not found", "debug": None})
            length = int(self.headers.get("Content-Length", 0))
            self._send(*receiver.patch(json.loads(self.rfile.read(length))))

        def do_GET(self):
            if self.path != f"{BASE}/active":
                return self._send(404, {"code": 404, "error": "not found", "debug": None})
            self._send(200, receiver.active)

        def log_message(self, *args):
            pass

    return Handler


class Link:
    """One receiver on a loopback port of its own, so that two visitors never share a switch."""

    def __init__(self):
        self.receiver = Receiver()

    def __enter__(self):
        self.server = HTTPServer(("127.0.0.1", 0), _handler(self.receiver))
        threading.Thread(target=self.server.serve_forever, args=(0.05,), daemon=True).start()
        return self

    def __exit__(self, *exc):
        self.server.shutdown()
        self.server.server_close()

    def call(self, method: str, path: str, body: dict | None = None) -> tuple[int, dict]:
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        try:
            connection.request(method, path, json.dumps(body) if body else None,
                               {"Content-Type": "application/json"})
            response = connection.getresponse()
            return response.status, json.loads(response.read())
        finally:
            connection.close()

    def order_switch(self, at_ticks: int) -> dict:
        body = {"sender_id": BACKUP_SENDER,
                "activation": {"mode": "activate_scheduled_absolute", "requested_time": tai(at_ticks)}}
        status, staged = self.call("PATCH", f"{BASE}/staged", body)
        validate(staged, "receiver-response-schema.json")
        return {"request": {"method": "PATCH", "path": f"{BASE}/staged", "body": body},
                "response": {"status": status}}

    def read_active(self) -> dict:
        active = self.call("GET", f"{BASE}/active")[1]
        validate(active, "receiver-response-schema.json")
        return active
