from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

from .feed import Hospital, RateLimited, Unavailable
from .hl7 import Hl7Error, parse
from .resilience import TokenBucket, with_retries
from .store import CrashAfterWrites, Store


@dataclass
class RunReport:
    pages: int = 0
    inserted: int = 0
    duplicates: int = 0
    quarantined: int = 0
    retries: int = 0
    rate_limited: int = 0
    rolled_back: int = 0
    log: list[str] = field(default_factory=list)


async def _ingest_source(
    h: Hospital,
    store: Store,
    bucket: TokenBucket,
    sem: asyncio.Semaphore,
    rep: RunReport,
    sleep: Callable[[float], Awaitable[None]],
    crash_source: str | None,
) -> None:
    page = store.next_page(h.name)
    more = True
    crashed = False
    while more:
        def note(n: int, exc: BaseException, name: str = h.name) -> None:
            rep.retries += 1
            if isinstance(exc, RateLimited):
                rep.rate_limited += 1
            rep.log.append(f"{name}: {type(exc).__name__}, retry {n}")

        async def op(p: int = page) -> tuple[list[str], bool]:
            async with sem:
                await bucket.acquire()
                return await h.fetch_page(p)

        raw, more = await with_retries(op, (RateLimited, Unavailable), sleep=sleep, on_retry=note)
        good, bad = [], []
        for m in raw:
            try:
                good.append(parse(m))
            except Hl7Error as exc:
                bad.append((str(exc), m))
        crash = 2 if (crash_source == h.name and not crashed) else None
        try:
            ins, dup = await asyncio.to_thread(store.load_page, h.name, page, good, bad, crash)
        except CrashAfterWrites:
            crashed = True
            rep.rolled_back += 1
            rep.log.append(f"{h.name}: crash mid-page {page}, transaction rolled back, page re-read")
            more = True
            continue
        rep.pages += 1
        rep.inserted += ins
        rep.duplicates += dup
        rep.quarantined += len(bad)
        page += 1


async def run(
    hospitals: list[Hospital],
    store: Store,
    rate: float = 40.0,
    burst: int = 4,
    concurrency: int = 3,
    crash_source: str | None = None,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> RunReport:
    rep = RunReport()
    bucket = TokenBucket(rate, burst, sleep=sleep)
    sem = asyncio.Semaphore(concurrency)
    await asyncio.gather(
        *(_ingest_source(h, store, bucket, sem, rep, sleep, crash_source) for h in hospitals)
    )
    return rep
