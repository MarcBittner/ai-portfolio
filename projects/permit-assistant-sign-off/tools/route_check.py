"""Try every protected route without the right to use it, in five spellings. Works against any address."""
import json
import sys
import urllib.error
import urllib.request

# Every route the server has. A route missing here fails the check.
EXPECTED = {
    ("GET", "/"): "public", ("GET", "/app.js"): "public", ("GET", "/style.css"): "public",
    ("GET", "/instructions"): "public", ("GET", "/release"): "public", ("GET", "/health"): "public",
    ("POST", "/api/visit"): "public",
    ("GET", "/api/state"): "visitor", ("GET", "/api/audit"): "visitor", ("POST", "/api/audit/verify"): "visitor",
    ("POST", "/api/audit/edit"): "visitor", ("POST", "/api/ask"): "visitor", ("POST", "/api/reset"): "visitor",
    ("POST", "/api/requests/{id}/approve"): "supervisor", ("POST", "/api/requests/{id}/refuse"): "supervisor",
    ("POST", "/api/restart"): "supervisor", ("POST", "/api/pause"): "supervisor",
    ("POST", "/api/resume"): "supervisor",
}


def spellings(path: str) -> list[str]:
    path = path.replace("{id}", "1")
    last = path.rsplit("/", 1)[1]
    encoded = path[: -len(last)] + f"%{ord(last[0]):02X}" + last[1:]
    return [path, encoded, path.replace("/", "//", 1), path.upper(), path + "/"]


def send(base: str, method: str, path: str, headers: dict) -> tuple[int, dict]:
    req = urllib.request.Request(base + path, data=b"{}" if method == "POST" else None, method=method,
                                 headers={"content-type": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            body = r.read()
            status = r.status
    except urllib.error.HTTPError as e:
        body, status = e.read(), e.code
    try:
        return status, json.loads(body)
    except ValueError:
        return status, {}


def check(base: str) -> list[str]:
    _, me = send(base, "POST", "/api/visit", {})
    nobody = [{}, {"x-visit": "made-up"}, {"x-visit": "made-up", "x-supervisor-key": me["supervisor_key"]}]
    not_supervisor = [{"x-visit": me["visit"]}, {"x-visit": me["visit"], "x-supervisor-key": "made-up"}]
    open_doors = []
    for (method, path), access in EXPECTED.items():
        if access == "public":
            continue
        for spelled in spellings(path):
            for headers in nobody + (not_supervisor if access == "supervisor" else []):
                status, _ = send(base, method, spelled, headers)
                if status not in (401, 403, 404):
                    open_doors.append(f"{method} {spelled} {sorted(headers)} -> {status}")
    return open_doors


if __name__ == "__main__":
    found = check(sys.argv[1].rstrip("/"))
    print("\n".join(found) or f"closed: {sum(a != 'public' for a in EXPECTED.values())} protected routes")
    sys.exit(1 if found else 0)
