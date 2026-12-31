"""Each visitor's own copy of the made-up registry, and the rule for handing an agent over."""

import secrets
import threading
from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from .data import AGENTS, RIGHTS
from .history import History

MAX_VISITORS = 300


class OutOfOrder(Exception):
    """The step does not fit the agent's present state."""


class NotConfirmable(Exception):
    """The new owner asked for rights the agent cannot be handed."""


@dataclass
class TokenRecord:
    client_id: str
    scope: str
    audiences: list[str]
    expires_at: float
    withdrawn: bool = False


@dataclass
class Agent:
    key: str
    client_id: str
    secret: str
    rights: list[str]
    asks_for: list[str]
    history: History
    stage: str = "found"  # found, checked, paused, handed_over
    version: int = 1
    held_token: str | None = None
    held_claims: dict | None = None
    runs: list[dict] = field(default_factory=list)

    @property
    def paused(self) -> bool:
        return self.stage == "paused"

    def require(self, stage: str) -> None:
        if self.stage != stage:
            raise OutOfOrder

    def confirm(self, rights: list[str]) -> list[str]:
        """A new owner takes over only what they tick, and never more than the agent had."""
        if not rights:
            raise NotConfirmable("Confirm at least one right, or leave the agent paused.")
        if not set(rights) <= set(self.rights):
            raise NotConfirmable("A handover can only keep or drop rights, never add one.")
        return [r for r in self.rights if r in rights]


class World:
    def __init__(self, visitor: str) -> None:
        self.visitor = visitor
        self.lock = threading.Lock()
        self.tokens: dict[str, TokenRecord] = {}
        self.locked_accounts: set[int] = set()
        self.closed_alerts: set[int] = set()
        self.tickets = 0
        self.agents = {key: self._new_agent(key, spec) for key, spec in AGENTS.items()}

    def _new_agent(self, key: str, spec: dict) -> Agent:
        now = datetime.now(UTC)
        history = History()
        may = ", ".join(RIGHTS[r] for r in spec["rights"])
        history.add(f"Registered. Owner: a security analyst. Rights: {may}.",
                    now - timedelta(days=200))
        history.add("The owner's last working day. Nothing about the agent was changed.",
                    (now - timedelta(days=1)).replace(hour=17, minute=0))
        return Agent(key=key, client_id=f"{self.visitor}.{key}", secret=secrets.token_urlsafe(24),
                     rights=list(spec["rights"]), asks_for=list(spec["rights"]), history=history)

    def agent_by_client_id(self, client_id: str) -> Agent | None:
        visitor, _, key = client_id.partition(".")
        return self.agents.get(key) if visitor == self.visitor else None


class Worlds:
    """Kept in memory only; the oldest visitor is dropped when the limit is reached."""

    def __init__(self) -> None:
        self._all: OrderedDict[str, World] = OrderedDict()
        self._lock = threading.Lock()

    def get(self, visitor: str | None) -> World | None:
        with self._lock:
            world = self._all.get(visitor or "")
            if world:
                self._all.move_to_end(world.visitor)
            return world

    def new(self) -> World:
        world = World(secrets.token_hex(16))
        with self._lock:
            self._all[world.visitor] = world
            while len(self._all) > MAX_VISITORS:
                self._all.popitem(last=False)
        return world

    def drop(self, visitor: str | None) -> None:
        with self._lock:
            self._all.pop(visitor or "", None)

    def by_client_id(self, client_id: str) -> World | None:
        return self.get(client_id.partition(".")[0])
