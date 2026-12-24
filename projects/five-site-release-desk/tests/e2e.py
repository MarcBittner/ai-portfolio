"""Drives the running site over HTTP: the page, the REST checks and the locked admin."""
import json
import sys
import urllib.error
import urllib.request

base = sys.argv[1].rstrip("/")


def call(path, body=None):
    data = json.dumps(body).encode() if body else None
    request = urllib.request.Request(base + path, data, {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, response.read().decode()
    except urllib.error.HTTPError as error:
        return error.code, ""


status, page = call("/")
assert status == 200 and "Five-site release desk" in page
pretty = "/wp-json/release-desk/v1"
assert len(json.loads(call(pretty + "/changes")[1])) == 4
for change, failed in (("hero", 3), ("form", 3), ("redirect", 1), ("composer", 4)):
    report = json.loads(call(pretty + "/check", {"change": change, "fixed": False})[1])
    assert report["failed"] == failed, (change, report["failed"])
    assert json.loads(call(pretty + "/release", {"change": change, "fixed": False})[1])["released"] is False
    assert json.loads(call(pretty + "/release", {"change": change, "fixed": True})[1])["released"] is True
assert call(pretty + "/check", {"change": "nope"})[0] == 404
for locked in ("/wp/wp-login.php", "/wp/xmlrpc.php", "/wp-json/wp/v2/users"):
    assert call(locked)[0] == 403, locked
print("e2e pass")
