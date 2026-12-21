"""Feature flags with phased rollout: a user is in a flag when a stable hash bucket (0-99) is below the rollout percentage."""
from __future__ import annotations

import threading
import zlib

DEFAULTS = {
    "returns_self_serve": {"percent": 100, "note": "Customers start a return without calling support"},
    "modify_order": {"percent": 100, "note": "Change a quantity before the order ships"},
    "genai_list_builder": {"percent": 50, "note": "Describe a project, get a starter list from the model"},
    "pro_dashboard_v2": {"percent": 100, "note": "Pro account dashboard with credit and quote data"},
}


def bucket(flag: str, user: str) -> int:
    return zlib.crc32(f"{flag}:{user}".encode()) % 100


class Flags:
    def __init__(self):
        self.lock = threading.Lock()
        self.data = {k: dict(v, killed=False) for k, v in DEFAULTS.items()}

    def enabled(self, flag: str, user: str) -> bool:
        f = self.data[flag]
        return not f["killed"] and bucket(flag, user) < f["percent"]

    def set(self, flag: str, percent: int | None = None, killed: bool | None = None):
        if flag not in self.data:
            raise KeyError(flag)
        with self.lock:
            if percent is not None:
                self.data[flag]["percent"] = max(0, min(100, int(percent)))
            if killed is not None:
                self.data[flag]["killed"] = bool(killed)

    def view(self, user: str) -> list[dict]:
        return [{"flag": k, **v, "bucket": bucket(k, user), "enabled": self.enabled(k, user)} for k, v in self.data.items()]
