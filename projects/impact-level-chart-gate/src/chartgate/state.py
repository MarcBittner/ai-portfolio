"""Release history per impact level. Held in memory; a deploy is recorded, no cluster is attached."""

import threading
from datetime import UTC, datetime

from . import rules
from .render import LEVELS, render

BASELINE = "Baseline 11.3.0"


class Refused(ValueError):
    pass


class Releases:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        with self.lock:
            self.history = {lv: [self._entry(1, BASELINE, "", "installed")] for lv in LEVELS}
            self.log: list[dict] = []

    @staticmethod
    def _entry(rev: int, name: str, override: str, action: str, sizing: str = "") -> dict:
        return {"revision": rev, "name": name, "values": override, "action": action, "sizing": sizing}

    def current(self, level: str) -> dict:
        return self.history[level][-1]

    def _record(self, level: str, name: str, override: str, action: str, sizing: str) -> dict:
        entry = self._entry(self.current(level)["revision"] + 1, name, override, action, sizing)
        self.history[level].append(entry)
        del self.history[level][:-20]
        at = datetime.now(UTC).strftime("%H:%M:%S UTC")
        self.log.insert(0, {"at": at, "level": level, **{k: entry[k] for k in ("revision", "name", "action")}})
        del self.log[30:]
        return entry

    def deploy(self, level: str, name: str, override: str) -> dict:
        with self.lock:
            i = LEVELS.index(level)
            if i and self.current(LEVELS[i - 1])["values"].strip() != override.strip():
                prev = LEVELS[i - 1].upper()
                raise Refused(f"{level.upper()} takes only what is running on {prev}. Deploy these values to {prev} first.")
            sizing = self.current(level)["sizing"]
            self._gate(level, override, sizing)
            return self._record(level, name, override, "deployed", sizing)

    def resize(self, level: str, sizing: str) -> dict:
        """A sizing change stays on its own level; the release values do not move."""
        with self.lock:
            now = self.current(level)
            self._gate(level, now["values"], sizing)
            return self._record(level, now["name"], now["values"], "resized to measured use", sizing)

    @staticmethod
    def _gate(level: str, override: str, sizing: str) -> None:
        blocking = [f for f in rules.evaluate(level, render(level, override, sizing)[1]) if f["blocking"]]
        if blocking:
            ids = ", ".join(sorted({f["rule"] for f in blocking}))
            raise Refused(f"Gate blocked {level.upper()}: {len(blocking)} finding(s) ({ids}). Nothing was released.")

    def rollback(self, level: str) -> dict:
        with self.lock:
            hist = self.history[level]
            now = (hist[-1]["values"], hist[-1]["sizing"])
            earlier = next((e for e in reversed(hist[:-1]) if (e["values"], e["sizing"]) != now), None)
            if earlier is None:
                raise Refused(f"{level.upper()} has no earlier release to go back to.")
            return self._record(level, earlier["name"], earlier["values"], f"rolled back to r{earlier['revision']}", earlier["sizing"])
