import http.client
import json


class Visitor:
    """One browser: keeps its session cookie."""

    def __init__(self, server):
        self.port = server.server_address[1]
        self.cookie = None

    def call(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        sent = dict(headers or {})
        if self.cookie:
            sent["Cookie"] = self.cookie
        if body is not None:
            sent["Content-Type"] = "application/json"
            body = json.dumps(body)
        conn.request(method, path, body=body, headers=sent)
        response = conn.getresponse()
        raw = response.read()
        if response.headers.get("Set-Cookie"):
            self.cookie = response.headers["Set-Cookie"].split(";")[0]
        conn.close()
        kind = response.headers.get("Content-Type", "")
        return response.status, json.loads(raw) if "json" in kind and raw else raw.decode()

    def ask(self, request, connection):
        status, answer = self.call("POST", "/api/ask", {"request": request, "connection": connection})
        assert status == 200, answer
        return answer

    def decide(self, card, verb="approve", **override):
        data = dict(next(a["data"] for a in card["actions"] if a["data"]["verb"] == verb))
        data.update(override)
        return self.call("POST", "/api/decide", data)


def shown(answer):
    customer = answer.get("customer") or {}
    return "".join(f["code"] for f in customer.get("fields", []) if f["held"] is None)


def facts(card):
    return {f["title"]: f["value"] for block in card["body"] if block["type"] == "FactSet" for f in block["facts"]}
