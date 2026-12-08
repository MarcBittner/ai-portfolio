"""Password check plus RFC 6238 TOTP, stdlib only. A session only reaches data
after both steps."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import struct
import time

SESSION_TTL = 3600
PENDING_TTL = 300
MAX_FAILURES = 5
LOCKOUT_SECONDS = 60


def hotp(secret: bytes, counter: int, digits: int = 6) -> str:
    mac = hmac.new(secret, struct.pack(">Q", counter), hashlib.sha1).digest()
    off = mac[-1] & 0x0F
    code = (struct.unpack(">I", mac[off:off + 4])[0] & 0x7FFFFFFF) % (10 ** digits)
    return str(code).zfill(digits)


def totp(secret: bytes, at: float | None = None, step: int = 30, digits: int = 6) -> str:
    return hotp(secret, int((time.time() if at is None else at) // step), digits)


def totp_secret_for(email: str) -> bytes:
    return hashlib.sha256(b"synthetic-totp-seed:" + email.encode()).digest()[:20]


def b32(secret: bytes) -> str:
    return base64.b32encode(secret).decode().rstrip("=")


def verify_totp(secret: bytes, code: str, at: float | None = None, window: int = 1) -> bool:
    now = time.time() if at is None else at
    code = code.strip()
    return any(hmac.compare_digest(totp(secret, now + d * 30), code)
               for d in range(-window, window + 1))


def hash_password(password: str, salt: bytes) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 30_000).hex()


class Sessions:
    def __init__(self, clock=time.time):
        self.clock = clock
        self.pending: dict[str, tuple[str, float]] = {}
        self.active: dict[str, tuple[str, float]] = {}
        self.failures: dict[str, list[float]] = {}

    def locked(self, email: str) -> bool:
        now = self.clock()
        recent = [t for t in self.failures.get(email, []) if now - t < LOCKOUT_SECONDS]
        self.failures[email] = recent
        return len(recent) >= MAX_FAILURES

    def fail(self, email: str) -> None:
        self.failures.setdefault(email, []).append(self.clock())

    def start(self, user_id: str) -> str:
        token = "p_" + secrets.token_urlsafe(24)
        self.pending[token] = (user_id, self.clock() + PENDING_TTL)
        return token

    def finish(self, pending_token: str) -> str | None:
        entry = self.pending.pop(pending_token, None)
        if not entry or entry[1] < self.clock():
            return None
        token = "s_" + secrets.token_urlsafe(24)
        self.active[token] = (entry[0], self.clock() + SESSION_TTL)
        return token

    def pending_user(self, pending_token: str) -> str | None:
        entry = self.pending.get(pending_token)
        return entry[0] if entry and entry[1] >= self.clock() else None

    def resolve(self, token: str) -> str | None:
        entry = self.active.get(token)
        if not entry or entry[1] < self.clock():
            return None
        return entry[0]

    def revoke(self, token: str) -> None:
        self.active.pop(token, None)
