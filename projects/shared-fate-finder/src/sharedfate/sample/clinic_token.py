"""The signed token the sample service expects, made without importing the service."""

import hashlib
import hmac
from functools import lru_cache


@lru_cache(1024)
def token(account_id: int) -> str:
    return f"{account_id}.{hmac.new(b'lab-only', str(account_id).encode(), hashlib.sha256).hexdigest()[:16]}"
