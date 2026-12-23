"""Walks the running container: crawl, refused launch, every fix, approved launch, reset."""
import json
import sys
import urllib.error
import urllib.request

BASE = sys.argv[1].rstrip("/")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


opener = urllib.request.build_opener(NoRedirect)


def get(path, body=None):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(BASE + path, data=data, headers={"Content-Type": "application/json"})
    try:
        with opener.open(req, timeout=60) as r:
            return r.status, r.read().decode(), r.headers
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(), e.headers


def api(name, body=None, expect=200):
    status, text, _ = get("/?rest_route=/gate/v1/" + name, body)
    assert status == expect, (name, status, text[:300])
    return json.loads(text)


def faults(state):
    return [(r["old"], f["code"]) for r in state["report"]["rows"] for f in r["faults"]]


assert get("/health")[0] == 200
api("reset", {})
state = api("audit", {})
found = faults(state)
assert sorted(c for _, c in found) == sorted(
    ["missing", "temporary", "noindex", "canonical", "schema", "schema", "sitemap", "orphan", "hero"]), found
assert state["report"]["blocked_answer_bots"] == ["OAI-SearchBot", "PerplexityBot"]
assert get("/kubernetes-optimization/")[0] == 404
api("launch", {}, expect=409)

for _ in range(20):
    if not faults(state):
        break
    url, code = faults(state)[0]
    state = api("fix", {"url": url, "code": code})
assert not faults(state), faults(state)
for bot in ("OAI-SearchBot", "PerplexityBot"):
    state = api("bot", {"bot": bot, "allowed": True})
assert api("launch", {})["launched"]

status, _, headers = get("/kubernetes-optimization/")
assert (status, headers["Location"]) == (301, "/platform/rightsizing/")
assert '"FAQPage"' in get("/faq/")[1]
for path in ("/platform/", "/pricing/", "/robots.txt", "/sitemap.xml", "/"):
    status, text, _ = get(path)
    assert status == 200 and "localhost" not in text, (path, status)
assert get("/wp-login.php")[0] == 403
assert get("/wp-content/database/.ht.sqlite")[0] == 403
api("reset", {})
assert api("state")["report"] is None
print("e2e ok")
