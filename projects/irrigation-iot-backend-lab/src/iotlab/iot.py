"""In-memory IoT Core: MQTT topic filters, retained Device Shadows with versions and deltas, topic rules."""
from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field


def topic_matches(filt: str, topic: str) -> bool:
    f, t = filt.split("/"), topic.split("/")
    for i, part in enumerate(f):
        if part == "#":
            return i == len(f) - 1
        if i >= len(t) or (part != "+" and part != t[i]):
            return False
    return len(f) == len(t)


def shadow_delta(desired: dict, reported: dict) -> dict:
    out = {}
    for k, v in desired.items():
        if isinstance(v, dict) and isinstance(reported.get(k), dict):
            sub = shadow_delta(v, reported[k])
            if sub:
                out[k] = sub
        elif reported.get(k) != v:
            out[k] = v
    return out


@dataclass
class Shadow:
    desired: dict = field(default_factory=dict)
    reported: dict = field(default_factory=dict)
    version: int = 0

    def document(self) -> dict:
        return {"state": {"desired": self.desired, "reported": self.reported, "delta": shadow_delta(self.desired, self.reported)}, "version": self.version}


def _merge(base: dict, patch: dict) -> None:
    for k, v in patch.items():
        if v is None:
            base.pop(k, None)
        elif isinstance(v, dict) and isinstance(base.get(k), dict):
            _merge(base[k], v)
        else:
            base[k] = v


@dataclass
class Message:
    topic: str
    payload: dict
    ts: float


class IotCore:
    def __init__(self, clock: Callable[[], float] = time.time):
        self.clock = clock
        self.shadows: dict[str, Shadow] = {}
        self.rules: list[tuple[str, str, Callable[[Message], None]]] = []
        self.log: list[dict] = []
        self.dead_letters: list[dict] = []

    def add_rule(self, name: str, topic_filter: str, action: Callable[[Message], None]) -> None:
        self.rules.append((name, topic_filter, action))

    def publish(self, topic: str, payload: dict) -> dict:
        msg = Message(topic, payload, self.clock())
        fired = []
        parts = topic.split("/")
        if len(parts) >= 5 and parts[:2] == ["$aws", "things"] and parts[3:5] == ["shadow", "update"]:
            self._shadow_update(parts[2], payload)
            fired.append("shadow")
        for name, filt, action in self.rules:
            if topic_matches(filt, topic):
                try:
                    action(msg)
                    fired.append(name)
                except Exception as exc:
                    self.dead_letters.append({"rule": name, "topic": topic, "error": str(exc)})
                    fired.append(f"{name}:error")
        entry = {"topic": topic, "payload": payload, "rules": fired}
        self.log.append(entry)
        return entry

    def _shadow_update(self, thing: str, payload: dict) -> None:
        sh = self.shadows.setdefault(thing, Shadow())
        state = payload.get("state", {})
        _merge(sh.desired, state.get("desired", {}))
        _merge(sh.reported, state.get("reported", {}))
        sh.version += 1

    def shadow(self, thing: str) -> dict:
        return self.shadows.setdefault(thing, Shadow()).document()
