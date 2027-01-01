"""The switch in front of both sides: sends each system's requests to old or new by its share."""

import asyncio

import aiohttp
from aiohttp import web

from .estate import SYSTEMS


class Switch:
    def __init__(self, session, sides: dict[str, str], moved: set[str]):
        self.session, self.sides = session, sides
        self.share = {s: 100 if s in moved else 0 for s in SYSTEMS}
        # Readers and calls between systems are counted apart, so that readers get exactly the share.
        self.seen = {(s, inner): 0 for s in SYSTEMS for inner in (False, True)}
        self.open = {s: asyncio.Event() for s in SYSTEMS}
        for gate in self.open.values():
            gate.set()
        self.busy = {s: 0 for s in SYSTEMS}
        self.calls_across = 0

    def app(self) -> web.Application:
        app = web.Application()
        app.router.add_route("*", "/{system}", self.forward)
        return app

    def set_share(self, system: str, share: int) -> None:
        self.share[system] = share
        self.seen[system, False] = self.seen[system, True] = 0

    def pick(self, system: str, inner: bool = False) -> str:
        """Exactly share% of requests, evenly spread: the n-th goes new when the running quota steps up."""
        n, share = self.seen[system, inner], self.share[system]
        self.seen[system, inner] += 1
        return "new" if (n + 1) * share // 100 > n * share // 100 else "old"

    async def hold(self, systems) -> None:
        """Make new requests wait and let running ones finish, for the moment the data changes hands."""
        for s in systems:
            self.open[s].clear()
        while any(self.busy[s] for s in systems):
            await asyncio.sleep(0.002)

    def release(self, systems) -> None:
        for s in systems:
            self.open[s].set()

    async def forward(self, request: web.Request) -> web.Response:
        system, caller = request.match_info["system"], request.headers.get("X-From")
        # A call made while answering a reader is never held: its caller is itself being waited for.
        if not caller:
            await self.open[system].wait()
        side = self.pick(system, inner=bool(caller))
        if caller and caller != side:
            self.calls_across += 1
        self.busy[system] += 1
        try:
            async with self.session.request(
                request.method, f"{self.sides[side]}/do/{system}", params=request.query
            ) as answer:
                return web.Response(status=answer.status, body=await answer.read(), headers={"X-Side": side})
        except (TimeoutError, aiohttp.ClientError):
            return web.Response(status=503, headers={"X-Side": side})
        finally:
            self.busy[system] -= 1
