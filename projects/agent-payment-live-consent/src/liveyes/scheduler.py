"""Who gets a place, who is told to wait, who is turned away, and when servers come and go.

It never reads a clock: the caller passes the time, so the running service and the load run share it.
"""
import math
from collections import deque
from dataclasses import dataclass, field


@dataclass
class Server:
    number: int
    ready_at: float
    state: str = "ready"  # booting, ready or draining
    sessions: set = field(default_factory=set)


class Scheduler:
    def __init__(self, per_server=50, min_servers=4, max_servers=36, boot_s=40, max_wait_s=20, session_s=20,
                 calm_s=30):
        self.per_server, self.min, self.max = per_server, min_servers, max_servers
        self.boot_s, self.max_wait_s, self.session_s, self.calm_s = boot_s, max_wait_s, session_s, calm_s
        self.servers: dict[int, Server] = {}
        self.placed: dict = {}  # session -> server number
        self.queue: deque = deque()
        self.moved_queue: deque = deque()  # sessions already begun: always served before newcomers
        self.arrivals: deque = deque()
        self.started_servers = self.switched_off = self.switched_off_with_sessions = 0
        self._next = 0
        self._calm_since = None
        for _ in range(min_servers):
            self._add(0, "ready")

    def _add(self, ready_at, state):
        self.servers[self._next] = Server(self._next, ready_at, state)
        self._next += 1

    def _free(self) -> int:
        return sum(self.per_server - len(s.sessions) for s in self.servers.values() if s.state == "ready")

    @property
    def reserve(self) -> int:
        """One server's places stay empty, so the sessions of a dead server have somewhere to go."""
        return self.per_server

    def _place(self, sid):
        server = min((s for s in self.servers.values() if s.state == "ready" and len(s.sessions) < self.per_server),
                     key=lambda s: (len(s.sessions), s.number))
        server.sessions.add(sid)
        self.placed[sid] = server.number

    def _fill(self) -> list:
        started = []
        while self.moved_queue and self._free() > 0:
            started.append(self.moved_queue.popleft())
            self._place(started[-1])
        while self.queue and not self.moved_queue and self._free() > self.reserve:
            started.append(self.queue.popleft())
            self._place(started[-1])
        return started

    def wait_estimate(self, now) -> int | None:
        """Seconds until a newcomer would get a place, or None when that is beyond the limit."""
        position = len(self.queue) + len(self.moved_queue) + 1
        ready = sum(s.state == "ready" for s in self.servers.values()) * self.per_server
        booting = [max(s.ready_at - now, 0) for s in self.servers.values() if s.state == "booting"]
        freed_per_s = max(ready - self.reserve, 0) / self.session_s * 0.85  # kept low: places free up unevenly
        for t in range(1, self.max_wait_s + 1):
            if freed_per_s * t + self.per_server * sum(b <= t for b in booting) >= position:
                return t
        return None

    def arrive(self, sid, now) -> tuple[str, int]:
        self.arrivals.append(now)
        if not self.queue and not self.moved_queue and self._free() > self.reserve:
            self._place(sid)
            return "started", 0
        wait = self.wait_estimate(now)
        if wait is None:
            return "turned_away", 0
        self.queue.append(sid)
        return "waiting", wait

    def finish(self, sid, now) -> list:
        number = self.placed.pop(sid, None)
        if number is not None and number in self.servers:
            self.servers[number].sessions.discard(sid)
        return self._fill()

    def kill(self, number, now) -> list:
        """The server is gone. Returns its sessions; those with no place yet are first in line."""
        dead = self.servers.pop(number)
        moved = sorted(dead.sessions)
        for sid in moved:
            del self.placed[sid]
            self.moved_queue.append(sid)
        self._fill()
        return moved

    def needed(self, now) -> int:
        while self.arrivals and self.arrivals[0] <= now - self.session_s:
            self.arrivals.popleft()
        # A quarter more than the recent arrivals, so a queue from a cold start drains. Waiting people are among
        # those arrivals already; counting them again buys far too much.
        demand = max(len(self.arrivals) * 1.25, len(self.placed) + len(self.moved_queue))
        return min(max(math.ceil((demand + self.reserve) / self.per_server), self.min), self.max)

    def tick(self, now) -> list:
        """Once a second. Returns the waiting sessions that now start."""
        for s in self.servers.values():
            if s.state == "booting" and s.ready_at <= now:
                s.state = "ready"
        need = self.needed(now)
        active = [s for s in self.servers.values() if s.state != "draining"]
        if need > len(active):
            self._calm_since = None
            draining = [s for s in self.servers.values() if s.state == "draining"]
            for s in draining[:need - len(active)]:
                s.state = "ready"
            for _ in range(need - len(active) - len(draining[:need - len(active)])):
                self._add(now + self.boot_s, "booting")
                self.started_servers += 1
        elif need < len(active):
            self._calm_since = now if self._calm_since is None else self._calm_since
            if now - self._calm_since >= self.calm_s:
                # Empty it first: a draining server takes nothing new and is switched off only when empty.
                emptiest = sorted(active, key=lambda s: (s.state != "booting", len(s.sessions), -s.number))
                for s in emptiest[:len(active) - need]:
                    s.state = "draining"
        else:
            self._calm_since = None
        for number in [n for n, s in self.servers.items() if s.state == "draining" and not s.sessions]:
            self.switched_off_with_sessions += bool(self.servers[number].sessions)
            del self.servers[number]
            self.switched_off += 1
        return self._fill()
