"""Shared $0 completion path for every portfolio demo.

Chain: cache -> free OpenRouter models (one or more keys) -> small CPU model
(llama.cpp / Ollama, OpenAI-compatible) -> deterministic offline text. Per-visitor
and per-day limits apply ONLY to the OpenRouter tier, to keep one visitor from draining
its metered free quota (50 free-model requests/day on a key with < ~9 credits purchased);
an over-limit visitor falls through to the CPU tier. The CPU tier is limited by a
concurrency cap with a short queue, never by visitor quota.
Every reply says which tier answered, so a UI can label the small fallback model.
"""

import hashlib
import json
import os
import threading
import time
import urllib.error
import urllib.request
from collections import OrderedDict, defaultdict, deque

KEYS = [
    k.strip()
    for k in os.environ.get("OPENROUTER_API_KEYS", os.environ.get("OPENROUTER_API_KEY", "")).split(",")
    if k.strip()
]
FREE_MODELS = [
    m.strip()
    for m in os.environ.get(
        "FREE_MODELS", "google/gemma-4-31b-it:free,nvidia/nemotron-3-nano-30b-a3b:free,google/gemma-4-26b-a4b-it:free"
    ).split(",")
    if m.strip()
][:3]
FALLBACK_URL = os.environ.get("FALLBACK_URL", "").rstrip("/")
FALLBACK_MODEL = os.environ.get("FALLBACK_MODEL", "qwen2.5-1.5b-instruct")
UPSTREAM_DAILY = int(os.environ.get("UPSTREAM_DAILY_BUDGET", "40"))
VISITOR_HOURLY = int(os.environ.get("VISITOR_HOURLY", "10"))
VISITOR_DAILY = int(os.environ.get("VISITOR_DAILY", "30"))
FALLBACK_CONCURRENCY = int(os.environ.get("FALLBACK_CONCURRENCY", "2"))
FALLBACK_QUEUE = int(os.environ.get("FALLBACK_QUEUE", "20"))
FALLBACK_WAIT = float(os.environ.get("FALLBACK_WAIT", "60"))
CACHE_MAX = int(os.environ.get("CACHE_MAX", "2000"))
TIMEOUT = float(os.environ.get("FREEPATH_TIMEOUT", "40"))
MAX_PROMPT_CHARS = int(os.environ.get("FREEPATH_MAX_CHARS", "8000"))

FALLBACK_LABEL = "small fallback model (CPU, {m}) - shorter and less capable than the free hosted models"


class Limiter:
    """Sliding-window per-visitor limits plus a UTC-day budget for upstream calls."""

    def __init__(self):
        self._lock = threading.Lock()
        self._hits: dict[str, deque] = defaultdict(deque)
        self._day = ""
        self._upstream = 0

    def _today(self) -> str:
        return time.strftime("%Y-%m-%d", time.gmtime())

    def allow_visitor(self, visitor: str, now: float | None = None) -> str | None:
        now = time.time() if now is None else now
        with self._lock:
            q = self._hits[visitor]
            while q and now - q[0] > 86400:
                q.popleft()
            if len(q) >= VISITOR_DAILY:
                return "daily"
            if sum(1 for t in q if now - t <= 3600) >= VISITOR_HOURLY:
                return "hourly"
            q.append(now)
            return None

    def take_upstream(self) -> bool:
        with self._lock:
            d = self._today()
            if d != self._day:
                self._day, self._upstream = d, 0
            if self._upstream >= UPSTREAM_DAILY:
                return False
            self._upstream += 1
            return True

    def exhaust(self) -> None:
        with self._lock:
            self._day, self._upstream = self._today(), UPSTREAM_DAILY

    def stats(self) -> dict:
        with self._lock:
            used = self._upstream if self._day == self._today() else 0
        return {
            "upstream_used_today": used,
            "upstream_daily_budget": UPSTREAM_DAILY,
            "visitor_hourly": VISITOR_HOURLY,
            "visitor_daily": VISITOR_DAILY,
            "fallback_concurrency": FALLBACK_CONCURRENCY,
            "fallback_queue": FALLBACK_QUEUE,
        }


class Gate:
    """At most ``slots`` calls in flight, ``queue`` more waiting up to ``wait`` seconds."""

    def __init__(self, slots: int, queue: int, wait: float):
        self._sem = threading.Semaphore(max(1, slots))
        self._lock = threading.Lock()
        self._queue = queue
        self._wait = wait
        self._waiting = 0

    def acquire(self) -> bool:
        if self._sem.acquire(blocking=False):
            return True
        with self._lock:
            if self._waiting >= self._queue:
                return False
            self._waiting += 1
        try:
            return self._sem.acquire(timeout=self._wait)
        finally:
            with self._lock:
                self._waiting -= 1

    def release(self) -> None:
        self._sem.release()


class Cache:
    def __init__(self, maxsize: int = CACHE_MAX):
        self.maxsize = maxsize
        self._d: OrderedDict[str, dict] = OrderedDict()
        self._lock = threading.Lock()
        self.hits = 0
        self.misses = 0

    @staticmethod
    def key(messages: list[dict], model: str | None, max_tokens: int | None) -> str:
        blob = json.dumps([messages, model, max_tokens], sort_keys=True)
        return hashlib.sha256(blob.encode()).hexdigest()

    def get(self, k: str) -> dict | None:
        with self._lock:
            v = self._d.get(k)
            if v is None:
                self.misses += 1
                return None
            self._d.move_to_end(k)
            self.hits += 1
            return v

    def put(self, k: str, v: dict) -> None:
        with self._lock:
            self._d[k] = v
            self._d.move_to_end(k)
            while len(self._d) > self.maxsize:
                self._d.popitem(last=False)

    def __len__(self) -> int:
        return len(self._d)


limiter = Limiter()
fallback_gate = Gate(FALLBACK_CONCURRENCY, FALLBACK_QUEUE, FALLBACK_WAIT)
cache = Cache()


def _post(url: str, payload: dict, key: str | None = None) -> dict:
    headers = {"content-type": "application/json"}
    if key:
        headers["authorization"] = f"Bearer {key}"
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:  # noqa: S310 - fixed hosts
        return json.loads(r.read().decode())


def _text(data: dict) -> str:
    t = data["choices"][0]["message"]["content"]
    if not isinstance(t, str) or not t.strip():
        raise ValueError("empty completion")
    return t


class Busy(Exception):
    pass


def _free(messages: list[dict], max_tokens: int | None, visitor: str) -> tuple[str, str]:
    if not KEYS:
        raise RuntimeError("no OpenRouter key configured")
    if limiter.allow_visitor(visitor):
        raise RuntimeError("visitor over OpenRouter allowance")
    last: Exception = RuntimeError("no OpenRouter key configured")
    for key in KEYS:
        if not limiter.take_upstream():
            raise RuntimeError("upstream daily budget spent")
        payload = {"model": FREE_MODELS[0], "models": FREE_MODELS, "messages": messages}
        if max_tokens:
            payload["max_tokens"] = max_tokens
        try:
            data = _post("https://openrouter.ai/api/v1/chat/completions", payload, key)
            return _text(data), str(data.get("model") or FREE_MODELS[0])
        except urllib.error.HTTPError as e:
            last = e
            if e.code == 429:
                limiter.exhaust()
                break
        except (urllib.error.URLError, OSError, KeyError, ValueError, TimeoutError) as e:
            last = e
    raise RuntimeError(f"free tier failed: {type(last).__name__}")


def _fallback(messages: list[dict], max_tokens: int | None) -> tuple[str, str]:
    if not FALLBACK_URL:
        raise RuntimeError("no fallback model configured")
    if not fallback_gate.acquire():
        raise Busy()
    try:
        payload = {"model": FALLBACK_MODEL, "messages": messages, "max_tokens": max_tokens or 256}
        data = _post(f"{FALLBACK_URL}/v1/chat/completions", payload)
        return _text(data), FALLBACK_MODEL
    finally:
        fallback_gate.release()


def _offline(messages: list[dict]) -> str:
    last = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")
    return (
        "[offline] No language model is reachable right now (all free quotas are spent and the "
        f"fallback model is down). Your input was: {last.strip()[:200]}"
    )


def complete(messages: list[dict], visitor: str, model: str | None = None, max_tokens: int | None = None) -> dict:
    """Returns {text, tier, model, label, cached, limit}. ``limit`` is "busy" (text empty)
    only when the CPU tier's queue is full or times out; visitor quota never blocks a reply."""
    if sum(len(str(m.get("content", ""))) for m in messages) > MAX_PROMPT_CHARS:
        raise ValueError(f"prompt over {MAX_PROMPT_CHARS} characters")
    ck = cache.key(messages, model, max_tokens)
    hit = cache.get(ck)
    if hit:
        return {**hit, "cached": True, "limit": None}
    busy = False
    for tier, fn in (
        ("free", lambda: _free(messages, max_tokens, visitor)),
        ("fallback", lambda: _fallback(messages, max_tokens)),
    ):
        try:
            text, used = fn()
        except Busy:
            busy = True
            continue
        except (urllib.error.URLError, OSError, KeyError, ValueError, TimeoutError, RuntimeError):
            continue
        label = FALLBACK_LABEL.format(m=used) if tier == "fallback" else f"free hosted model ({used})"
        out = {"text": text, "tier": tier, "model": used, "label": label}
        if tier == "free":
            cache.put(ck, out)
        return {**out, "cached": False, "limit": None}
    if busy:
        return {
            "text": "",
            "tier": "limited",
            "model": None,
            "cached": False,
            "limit": "busy",
            "label": "small fallback model is busy, try again shortly",
        }
    return {
        "text": _offline(messages),
        "tier": "offline",
        "model": "offline",
        "label": "offline text (no model reachable)",
        "cached": False,
        "limit": None,
    }


def status() -> dict:
    return {
        "keys": len(KEYS),
        "free_models": FREE_MODELS,
        "fallback": {"url_set": bool(FALLBACK_URL), "model": FALLBACK_MODEL},
        "cache": {"entries": len(cache), "hits": cache.hits, "misses": cache.misses},
        **limiter.stats(),
    }
