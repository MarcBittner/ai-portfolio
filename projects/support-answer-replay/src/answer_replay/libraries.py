"""One copy of the sample library for each visitor, so that nobody finds the data another person left behind."""
import shutil
import threading
import uuid
from collections import OrderedDict
from pathlib import Path

from .llm import Chat
from .models import digest
from .service import Service

KEEP = 40


class Libraries:
    """A visitor holds a secret key. The name of a copy is a hash of it: it lets an assistant read, and no more."""

    def __init__(self, folder: Path, chat: Chat | None = None, keep: int = KEEP):
        self.folder, self.chat, self.keep = folder, chat, keep
        self.guard = threading.Lock()
        self.sample = Service(folder / "sample", chat)
        self.copies: OrderedDict[str, Service] = OrderedDict()

    def named(self, name: str) -> Service | None:
        with self.guard:
            if name in self.copies:
                self.copies.move_to_end(name)
            return self.copies.get(name)

    def of_visitor(self, key: str | None) -> Service | None:
        return self.named(digest(key)) if key else None

    def new(self) -> tuple[str, Service]:
        key = uuid.uuid4().hex
        service = Service(self.folder / digest(key), self.chat)
        with self.guard:
            self.copies[service.name] = service
            late = [self.copies.popitem(last=False)[1] for _ in range(len(self.copies) - self.keep)]
        for old in late:
            old.close()
            shutil.rmtree(self.folder / old.name, ignore_errors=True)
        return key, service
