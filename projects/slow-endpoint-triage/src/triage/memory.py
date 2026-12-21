"""Second adapter for the PartnerStore port: plain Python lists, no SQL."""

from __future__ import annotations


class MemoryStore:
    def __init__(self, partners: list[tuple[int, str]], events: list[tuple[int, int, int]]) -> None:
        self._partners = partners
        self._by_partner: dict[int, list[tuple[int, int]]] = {}
        for pid, ts, cents in events:
            self._by_partner.setdefault(pid, []).append((ts, cents))
        self.queries = 0
        self._index = False

    def has_index(self) -> bool:
        return self._index

    def set_index(self, on: bool) -> None:
        self._index = on

    def partners(self) -> list[tuple[int, str]]:
        self.queries += 1
        return self._partners

    def events_for(self, partner_id: int) -> list[tuple[int, int]]:
        self.queries += 1
        return self._by_partner.get(partner_id, [])

    def totals(self) -> list[tuple[int, str, int, int]]:
        self.queries += 1
        return [(pid, n, len(self._by_partner.get(pid, [])), sum(c for _, c in self._by_partner.get(pid, []))) for pid, n in self._partners]
