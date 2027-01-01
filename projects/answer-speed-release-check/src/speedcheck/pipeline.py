"""The four steps, run as real asyncio tasks. A model call is replayed by waiting its recorded time.

The event loop's clock jumps to the next timer, so the order, the waiting and the time limit are
asyncio's own while forty questions take milliseconds.
"""

import asyncio

CHANGES = {"side": "Run steps side by side", "small": "Smaller model for the writing step",
           "skip": "Skip the check step"}
SOURCES = {"ok": "Both sources answer", "once": "Notes source fails once", "down": "Notes source stays down"}


class _JumpLoop(asyncio.SelectorEventLoop):
    def __init__(self):
        super().__init__()
        self._now = 0.0
        select = self._selector.select

        def jump(timeout=None):
            if timeout:
                self._now += timeout
                timeout = 0
            return select(timeout)

        self._selector.select = jump

    def time(self):
        return self._now


class _Down(Exception):
    pass


async def _answer(calls: dict, change: str | None, source: str, limit: float) -> dict:
    loop = asyncio.get_running_loop()
    started = loop.time()
    steps = []

    def now():
        return round(loop.time() - started, 3)

    async def step(name, call, attempt=1, fails=False, timeout=None):
        record = {"step": name, "attempt": attempt, "call": call, "start": now(), "status": "ok"}
        steps.append(record)
        try:
            async with asyncio.timeout(timeout):
                await asyncio.sleep(calls[call]["total_s"])
                if fails:
                    raise _Down
        except TimeoutError:
            record["status"] = "cut off"
        except _Down:
            record["status"] = "failed"
        record["end"] = now()
        return record["status"] == "ok"

    async def notes():
        call = "notes_blind" if change == "side" else "notes_chain"
        for attempt in (1, 2):
            left = limit - now()
            if left <= 0:
                break
            fails = source == "down" or (source == "once" and attempt == 1)
            if await step("notes", call, attempt, fails, left):
                return True
        return False

    if change == "side":
        _, found = await asyncio.gather(step("numbers", "numbers"), notes())
    else:
        await step("numbers", "numbers")
        found = await notes()

    small = "_small" if change == "small" else ""
    if found:
        variant = {"side": "blind", "small": "small"}.get(change, "chain")
        write, checker = f"write_{variant}", f"check_{variant}"
    else:
        write, checker = f"write{small}_gone", f"check{small}_gone"

    write_start = now()
    await step("write", write)
    shown, shown_start = write, write_start
    if change != "skip":
        shown, shown_start = checker, now()
        await step("check", checker)
    return {"steps": steps, "first_word_s": round(shown_start + calls[shown]["first_s"], 3), "end_s": now(),
            "shown": shown, "answer": calls[shown]["text"], "missing": not found}


def run_many(jobs: list[tuple[dict, str | None]], source: str, limit: float) -> list[dict]:
    """Each job is one question's recorded calls and the change it runs under (None: as it is today)."""

    async def everything():
        return await asyncio.gather(*(_answer(calls, change, source, limit) for calls, change in jobs))

    with asyncio.Runner(loop_factory=_JumpLoop) as runner:
        return runner.run(everything())


def run_one(calls: dict, change: str | None, source: str, limit: float) -> dict:
    return run_many([(calls, change)], source, limit)[0]
