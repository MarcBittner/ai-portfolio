"""Input hygiene before anything reaches a model: redaction, length cap, per-visitor rate limit."""
import re
import threading
import time

PATTERNS = [
    ("email", re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")),
    ("card number", re.compile(r"\b(?:\d[ -]?){13,16}\b")),
    ("phone", re.compile(r"(?<!\d)(?:\+?1[ .-]?)?\(?\d{3}\)?[ .-]?\d{3}[ .-]?\d{4}(?!\d)")),
]
MAX_LEN = 400


def redact(text: str) -> tuple[str, list[str]]:
    found: list[str] = []
    text = text.strip()[:MAX_LEN]
    for name, rx in PATTERNS:
        text, n = rx.subn(f"[{name} removed]", text)
        found += [name] * n
    return text, found


class RateLimiter:
    def __init__(self, limit: int = 20, window: float = 60.0) -> None:
        self.limit, self.window = limit, window
        self.hits: dict[str, list[float]] = {}
        self.lock = threading.Lock()

    def allow(self, key: str, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        with self.lock:
            recent = [t for t in self.hits.get(key, []) if now - t < self.window]
            ok = len(recent) < self.limit
            if ok:
                recent.append(now)
            self.hits[key] = recent
            return ok


limiter = RateLimiter()
