import json
import random
import time
import urllib.error
import urllib.request

RETRY_ON = {429, 500, 502, 503, 529}


def delay(attempt, retry_after=None, base=1.0, cap=30.0, rand=random.random):
    """Seconds to wait after failed try number `attempt` (0 first): the server's wait, plus jittered backoff."""
    return (retry_after or 0.0) + rand() * min(cap, base * 2**attempt)


def call_with_retry(send, attempts=6, sleep=time.sleep, rand=random.random):
    """`send()` returns (status, headers, body). Returns the last answer."""
    for attempt in range(attempts):
        status, headers, body = send()
        if status not in RETRY_ON or attempt == attempts - 1:
            return status, headers, body
        after = headers.get("retry-after")
        sleep(delay(attempt, float(after) if after and after.replace(".", "", 1).isdigit() else None, rand=rand))


def post_json(url, headers, payload, timeout=60):
    req = urllib.request.Request(url, json.dumps(payload).encode(), {"content-type": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, {k.lower(): v for k, v in r.headers.items()}, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, {k.lower(): v for k, v in e.headers.items()}, e.read().decode()
