# Plugging a demo into the shared free LLM path

One endpoint, OpenAI-compatible: `POST {LLM_GATEWAY_URL}/v1/chat/completions`.

Chain (first that answers wins): **cache -> free OpenRouter models -> small CPU model -> offline text.**

| Env var (on the gateway) | Meaning | Default |
|---|---|---|
| `OPENROUTER_API_KEYS` (or `OPENROUTER_API_KEY`) | comma-separated free-tier keys | none |
| `FREE_MODELS` | up to 3 `:free` model ids, tried in order by OpenRouter | gemma-4-31b, nemotron-3-nano-30b, gemma-4-26b |
| `UPSTREAM_DAILY_BUDGET` | max upstream calls per UTC day (key allows 50) | 40 |
| `VISITOR_HOURLY` / `VISITOR_DAILY` | per-visitor allowance (cache hits are free) | 10 / 30 |
| `FALLBACK_URL` / `FALLBACK_MODEL` | llama.cpp `llama-server` or Ollama base URL (serves `/v1/chat/completions`) | unset / qwen2.5-1.5b-instruct |
| `CACHE_MAX` | cached replies kept | 2000 |

| Env var (on each demo) | Meaning |
|---|---|
| `LLM_GATEWAY_URL` | base URL of the deployed gateway |

## Client snippet (stdlib only)

```python
import json, os, urllib.request

def gateway_chat(system, prompt, visitor="", max_tokens=400):
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                      {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        d = json.loads(r.read())
    return d["choices"][0]["message"]["content"], d["x_tier"], d["x_label"]
```

* Pass the end visitor's IP (or a session id) as `x-visitor-id`; otherwise every call counts against the demo server's address.
* **Show `x_label` in the UI** when `x_tier == "fallback"` or `"offline"`: the answer came from a small model and must be labelled as such.
* HTTP 429 body `{"error":{"limit":"hourly|daily"}}`: tell the visitor to come back later; do not retry.
* Use identical `system`/`prompt` text for the guided "try this" inputs: identical requests are served from the cache and cost no quota.
* `GET /v1/free/status` shows keys, budget used today, cache hits and whether a fallback is configured.

## Fallback model on Oracle (host row)

```
docker run -d --restart=always -p 127.0.0.1:8081:8080 -v models:/models ghcr.io/ggml-org/llama.cpp:server \
  -m /models/qwen2.5-1.5b-instruct-q4_k_m.gguf -c 4096 -t 2 --host 0.0.0.0 --port 8080
```
Then set `FALLBACK_URL=http://<box>:8081` on the gateway. Keep it off the public internet (bind to localhost or a private network the gateway can reach).
