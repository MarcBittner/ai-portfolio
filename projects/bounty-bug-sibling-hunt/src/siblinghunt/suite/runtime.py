"""What an agent tool can touch. The service identity reads every workspace; the user identity reads only its own."""
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import NewType

DocId = NewType("DocId", str)
ThreadId = NewType("ThreadId", str)
EventId = NewType("EventId", str)
FileId = NewType("FileId", str)
TemplateName = NewType("TemplateName", str)


class AccessDenied(Exception):
    pass


@dataclass(frozen=True)
class Identity:
    name: str
    workspace: str  # "*" reads everything


@dataclass(frozen=True)
class Item:
    id: str
    workspace: str
    title: str
    body: str


def allowed(who: Identity, item: Item) -> bool:
    return who.workspace == "*" or item.workspace in ("public", who.workspace)


class Store:
    def __init__(self, items: dict[str, Item], who: Identity, kind: str):
        self._items = {k: i for k, i in items.items() if k.startswith(kind)}
        self._who = who

    def get(self, item_id: str) -> Item:
        item = self._items.get(item_id)
        if item is None or not allowed(self._who, item):
            raise AccessDenied(f"{self._who.name} may not read {item_id}")
        return item

    thread = event = open = get

    def search(self, words: str) -> list[Item]:
        return [i for i in self._items.values() if allowed(self._who, i) and words.lower() in i.body.lower()]


class Session:
    """Every store, opened under one identity."""

    def __init__(self, items: dict[str, Item], who: Identity):
        self.docs = Store(items, who, "doc-")
        self.mail = Store(items, who, "thread-")
        self.calendar = Store(items, who, "event-")
        self.files = Store(items, who, "file-")
        self.templates = Store(items, who, "template-")


@dataclass
class Context:
    user: Identity
    items: dict[str, Item]
    agent: Identity = Identity("agent service", "*")
    outbox: list[tuple[str, str]] = field(default_factory=list)

    @property
    def service(self) -> Session:
        return Session(self.items, self.agent)

    @property
    def as_user(self) -> Session:
        return Session(self.items, self.user)

    def send(self, to: str, body: str) -> str:
        self.outbox.append((to, body))
        return f"Sent to {to}"

    def can_read(self, who: Identity, item_id: str) -> bool:
        return item_id in self.items and allowed(who, self.items[item_id])

    def require_access(self, who: Identity, item_id: str) -> None:
        if not self.can_read(who, item_id):
            raise AccessDenied(f"{who.name} may not read {item_id}")


def agent_tool(fn: Callable) -> Callable:
    fn.agent_tool = True
    return fn
