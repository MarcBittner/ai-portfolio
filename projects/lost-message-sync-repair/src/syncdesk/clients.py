"""The connector's side of the two APIs."""

import json
import urllib.error
import urllib.request

from .standins import PROJECT_ID

# Loopback only: an HTTP proxy set on the machine must not see these calls.
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class Unreachable(Exception):
    pass


def call(method, url, body=None, headers=None):
    data = body if isinstance(body, bytes) or body is None else json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json"} | (headers or {}))
    try:
        with OPENER.open(req, timeout=5) as res:
            raw = res.read()
    except urllib.error.HTTPError as err:
        raise Unreachable(f"answered {err.code}") from err
    except OSError as err:
        raise Unreachable("did not answer") from err
    return json.loads(raw) if raw else None


class TrackerClient:
    def __init__(self, base, key):
        self.base, self.headers = base, {"X-Api-Key": key}

    def url(self, slug, item_id=""):
        tail = f"{item_id}/" if item_id else ""
        return f"{self.base}/api/v2/workspaces/{slug}/projects/{PROJECT_ID}/work-items/{tail}"

    def all(self, slug):
        offset, rows = 0, []
        while offset is not None:
            page = call("GET", f"{self.url(slug)}?per_page=10&offset={offset}", headers=self.headers)
            rows += page["data"]
            offset = page["next"]
        return rows

    def get(self, slug, item_id):
        return call("GET", self.url(slug, item_id), headers=self.headers)

    def patch(self, slug, item_id, body):
        return call("PATCH", self.url(slug, item_id), body, self.headers)


class OldClient:
    def __init__(self, base, key):
        self.base, self.headers = base, {"Authorization": f"Token {key}"}

    def all(self, account):
        page, rows = 1, []
        while True:
            answer = call("GET", f"{self.base}/v1/{account}/tickets?page={page}", headers=self.headers)
            rows += answer["tickets"]
            if page >= answer["pages"]:
                return rows
            page += 1

    def get(self, account, number):
        return call("GET", f"{self.base}/v1/{account}/tickets/{number}", headers=self.headers)

    def post(self, account, number, body):
        return call("POST", f"{self.base}/v1/{account}/tickets/{number}", body, self.headers)
