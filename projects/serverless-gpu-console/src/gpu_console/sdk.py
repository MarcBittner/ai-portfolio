"""Small Python client for the console API (stdlib only)."""

from __future__ import annotations

import json
import urllib.error
import urllib.request


class ApiError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(f"{status}: {detail}")
        self.status = status
        self.detail = detail


class Client:
    def __init__(self, base_url: str, api_key: str = "demo-admin-a", timeout: float = 60):
        self.base = base_url.rstrip("/")
        self.key = api_key
        self.timeout = timeout

    def _call(self, method: str, path: str, body: dict | None = None):
        req = urllib.request.Request(
            self.base + path, method=method,
            data=json.dumps(body).encode() if body is not None else None,
            headers={"content-type": "application/json", "x-api-key": self.key})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            try:
                detail = json.loads(e.read()).get("detail", "")
            except ValueError:
                detail = e.reason
            raise ApiError(e.code, str(detail)) from None

    def endpoints(self) -> list[dict]:
        return self._call("GET", "/api/endpoints")

    def deploy(self, template: str, name: str, note: str = "") -> dict:
        return self._call("POST", "/api/endpoints",
                          {"template": template, "name": name, "note": note})

    def endpoint(self, endpoint_id: str) -> Endpoint:
        return Endpoint(self, endpoint_id)


class Endpoint:
    def __init__(self, client: Client, endpoint_id: str):
        self.c = client
        self.id = endpoint_id

    def run_sync(self, input: dict | None = None, gap_s: float | None = None) -> dict:
        return self.c._call("POST", f"/v2/{self.id}/runsync",
                            {"input": input or {}, "gap_s": gap_s})

    def advise(self) -> dict:
        return self.c._call("POST", f"/api/endpoints/{self.id}/advise")

    def apply(self, proposal_id: str, candidate: str | None = None) -> dict:
        return self.c._call("POST", f"/api/proposals/{proposal_id}/apply",
                            {"candidate": candidate})

    def undo(self) -> dict:
        return self.c._call("POST", f"/api/endpoints/{self.id}/undo")
