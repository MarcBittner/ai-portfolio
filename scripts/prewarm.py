"""Replays recorded guided requests into the llm-gateway cache. DATA (the JSONL) is prepended by prewarm.sh; runs inside the gateway container.
Idempotent: a cached request returns at once. Prints one line per request and exits 1 if any stayed uncached."""
import json
import sys
import time
import urllib.error
import urllib.request

URL = "http://127.0.0.1:8080/v1/chat/completions"
bad = 0
for n, line in enumerate(DATA.splitlines(), 1):
    if not line.strip():
        continue
    body = json.dumps({k: v for k, v in json.loads(line).items() if v is not None}).encode()
    t0 = time.time()
    state = "FAIL"
    for _ in range(12):
        req = urllib.request.Request(URL, body, {"Content-Type": "application/json", "X-Visitor-Id": "prewarm"})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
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
    bad += state not in ("HIT", "WARMED")
    print(f"{n} {state} {time.time() - t0:.1f}s", flush=True)
sys.exit(1 if bad else 0)
