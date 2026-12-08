"""Replays recorded guided requests into the llm-gateway cache. DATA (the JSONL) is prepended by prewarm.sh;
runs inside the gateway container. Idempotent: a cached request returns at once.
Prints "<n> <HIT|WARMED|FAIL...> <seconds>" per request; exits 1 if any stayed uncached."""
import json
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

URL = "http://127.0.0.1:8080/v1/chat/completions"
WORKERS = 4
DEADLINE = 900


def one(item):
    n, line = item
    body = json.dumps({k: v for k, v in json.loads(line).items() if v is not None}).encode()
    t0 = time.time()
    state = "FAIL"
    while time.time() - t0 < DEADLINE:
        req = urllib.request.Request(URL, body, {"Content-Type": "application/json", "X-Visitor-Id": "prewarm"})
        try:
            with urllib.request.urlopen(req, timeout=150) as r:
                d = json.loads(r.read())
            if d.get("x_tier") == "offline" or not d["choices"][0]["message"]["content"]:
                state = "OFFLINE"
                time.sleep(10)
                continue
            state = "HIT" if d.get("x_cached") else "WARMED"
            break
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(10)
                continue
            state = f"HTTP{e.code}"
            break
        except OSError:
            time.sleep(5)
    print(f"{n} {state} {time.time() - t0:.1f}s", flush=True)
    return state in ("HIT", "WARMED")


items = list(enumerate((x for x in DATA.splitlines() if x.strip()), 1))
with ThreadPoolExecutor(WORKERS) as ex:
    ok = list(ex.map(one, items))
print(f"{sum(ok)}/{len(ok)} cached", flush=True)
sys.exit(0 if all(ok) else 1)
