"""The agent's only way to the customer records: HTTP against the Web API."""

import http.client
import json
from urllib.parse import quote

from . import webapi


class Dataverse:
    def __init__(self, port, token, acting_for=None):
        self.conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        self.headers = {"Authorization": f"Bearer {token}", "Accept": "application/json", "OData-Version": "4.0"}
        if acting_for:
            self.headers["CallerObjectId"] = acting_for

    def request(self, method, path, body=None, headers=None):
        self.conn.request(method, webapi.BASE + path, body=None if body is None else json.dumps(body),
                          headers={**self.headers, "Content-Type": "application/json", **(headers or {})})
        response = self.conn.getresponse()
        raw = response.read()
        return response.status, json.loads(raw) if raw else None

    def find(self, name):
        condition = "name eq '" + name.replace("'", "''") + "'"
        return self.request("GET", f"/accounts?$filter={quote(condition)}")

    def account(self, account_id):
        return self.request("GET", f"/accounts({account_id})")

    def open_complaints(self, account_id):
        condition = quote(f"_customerid_value eq {account_id} and statecode eq 0")
        return self.request("GET", f"/incidents?$filter={condition}&$count=true")

    def update(self, account_id, body, version):
        return self.request("PATCH", f"/accounts({account_id})", body, {"If-Match": version})

    def close(self):
        self.conn.close()
