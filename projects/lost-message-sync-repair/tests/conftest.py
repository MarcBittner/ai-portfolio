import json
import secrets
import urllib.error
import urllib.request

import pytest

from syncdesk.app import start


@pytest.fixture(scope="session")
def server():
    running = start(port=0)
    yield running
    running.stop()


def request(url, method="GET", body=None, headers=None):
    data = body if isinstance(body, bytes) or body is None else json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=10) as res:
            return res.status, res.read()
    except urllib.error.HTTPError as err:
        return err.code, err.read()


class Visitor:
    def __init__(self, server):
        self.server = server
        self.id = secrets.token_hex(12)

    def call(self, path, body=None, expect=200):
        status, raw = request(
            self.server.url + path,
            "GET" if body is None else "POST",
            body,
            {"X-Visit": self.id, "Content-Type": "application/json"},
        )
        assert status == expect, (status, raw)
        return json.loads(raw)

    def state(self, job="OT-101"):
        return self.call(f"/api/state?job={job}")

    def change(self, fault, field="priority", value="urgent", job="OT-101", expect=200):
        return self.call("/api/change", {"job": job, "field": field, "value": value, "fault": fault}, expect)

    def compare(self, job="OT-101"):
        return self.call("/api/compare", {"job": job})


@pytest.fixture
def visitor(server):
    return Visitor(server)
