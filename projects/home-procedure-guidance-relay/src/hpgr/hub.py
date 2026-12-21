"""In-process fan-out of accepted events to every connected socket of a session.
One process holds the sockets; a second replica would need a shared pub/sub channel in place of this dict."""
from collections import defaultdict

from fastapi import WebSocket


class Hub:
    def __init__(self):
        self.rooms: dict[str, list[tuple[WebSocket, str]]] = defaultdict(list)

    def join(self, session: str, ws: WebSocket, role: str) -> None:
        self.rooms[session].append((ws, role))

    def leave(self, session: str, ws: WebSocket) -> None:
        self.rooms[session] = [(w, r) for w, r in self.rooms[session] if w is not ws]
        if not self.rooms[session]:
            del self.rooms[session]

    def roster(self, session: str) -> list[str]:
        return sorted(r for _, r in self.rooms.get(session, []))

    async def broadcast(self, session: str, event: dict) -> None:
        for ws, _ in list(self.rooms.get(session, [])):
            try:
                await ws.send_json(event)
            except Exception:
                self.leave(session, ws)
