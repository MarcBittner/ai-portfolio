"""Every name an old server answers to, and where a text uses one of them."""

import re
from dataclasses import dataclass, field

TOKEN = re.compile(r"[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*")


@dataclass(frozen=True)
class Record:
    owner: str
    type: str
    value: str
    ttl: int
    text: str


@dataclass(frozen=True)
class Server:
    name: str
    domain: str
    ip: str

    @property
    def fqdn(self) -> str:
        return f"{self.name}.{self.domain}".lower()


@dataclass(frozen=True)
class Use:
    text: str
    how: str  # name, address or alias
    alias: str = ""


@dataclass
class Names:
    server: Server
    # full alias name -> how it was reached, for example files.corp.example -> its CNAME record
    aliases: dict[str, Record] = field(default_factory=dict)
    # alias -> the record that has to change for it, at the end of any chain of aliases
    roots: dict[str, Record] = field(default_factory=dict)

    def uses(self, text: str) -> list[Use]:
        found: list[Use] = []
        seen: set[str] = set()
        whole = text.strip().rstrip(".").lower()
        for match in TOKEN.finditer(text):
            word = match.group().lower()
            if word in seen:
                continue
            use = self._use(word, match.group(), self._is_host(text, match.start(), word, whole))
            if use:
                seen.add(word)
                found.append(use)
        return found

    def _use(self, word: str, written: str, host_place: bool) -> Use | None:
        if word == self.server.ip:
            return Use(written, "address")
        if word in (self.server.name.lower(), self.server.fqdn):
            return Use(written, "name")
        if word in self.aliases:
            return Use(written, "alias", word)
        full = f"{word}.{self.server.domain}".lower()
        # "files" is also a plain word, so a short alias counts only where a host name stands.
        if host_place and full in self.aliases:
            return Use(written, "alias", full)
        return None

    @staticmethod
    def _is_host(text: str, start: int, word: str, whole: str) -> bool:
        return whole == word or text[max(0, start - 2) : start] in ("\\\\", "//")


def collect(server: Server, records: list[Record]) -> Names:
    """Follow A records to the old address and CNAME records to anything already known, until nothing new turns up."""
    names = Names(server)
    addresses: dict[str, set[str]] = {}
    for r in records:
        if r.type == "A":
            addresses.setdefault(r.owner, set()).add(r.value)
    for r in records:
        # A name with a second address keeps working when one server goes, so it is not a name of the old server alone.
        if r.type == "A" and addresses[r.owner] == {server.ip} and r.owner != server.fqdn:
            names.aliases[r.owner] = names.roots[r.owner] = r
    leading_to: dict[str, list[Record]] = {}
    for r in records:
        if r.type == "CNAME":
            leading_to.setdefault(r.value, []).append(r)
    known = [server.fqdn, *names.aliases]
    while known:
        target = known.pop()
        for r in leading_to.get(target, []):
            if r.owner not in names.aliases and r.owner != server.fqdn:
                names.aliases[r.owner] = r
                names.roots[r.owner] = names.roots.get(target, r)
                known.append(r.owner)
    return names
