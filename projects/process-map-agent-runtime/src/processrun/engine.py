"""The agent runtime: run ready steps concurrently, save each result, skip what is already saved."""

from __future__ import annotations

import asyncio
import os
import signal
from collections.abc import Callable

from .process import HANDLERS, STEPS, Env, Step
from .store import Store


def sigkill_self() -> None:
    os.kill(os.getpid(), signal.SIGKILL)


async def execute(store: Store, run_id: str, worker: int, pace: float = 1.0,
                  die: Callable[[], None] = sigkill_self) -> str:
    run = store.run(run_id)
    env = Env(store, run_id, run["case_id"])
    done = store.journal(run_id)
    store.set_status(run_id, "running")
    for step in STEPS:
        if step.id in done:
            store.start_span(run_id, step.id, worker, {}, "replayed")
            store.log(run_id, "restored saved result", step=step.id, worker=worker)

    async def one(step: Step) -> None:
        # A step sees only the outputs it declares, so context stays small and reproducible.
        context = {n: done[n] for n in step.needs}
        span = store.start_span(run_id, step.id, worker, context)
        store.log(run_id, "step started", step=step.id, span_id=span, worker=worker)
        await asyncio.sleep(step.seconds * pace)
        output = await HANDLERS[step.id](env, context)
        if output.get("new") is False:
            store.log(run_id, "duplicate write blocked", "warn", step=step.id, span_id=span, key=output["key"])
        # The worst moment to crash: the work happened, the result is not saved yet.
        if store.take_kill(run_id, step.id):
            store.log(run_id, "killing worker before the result is saved", "error", step=step.id, worker=worker)
            die()
        store.commit(run_id, step.id, output, worker)
        done[step.id] = output
        store.end_span(span)
        store.log(run_id, "step saved", step=step.id, span_id=span, worker=worker)

    running: dict[str, asyncio.Task] = {}
    try:
        while len(done) < len(STEPS):
            for step in STEPS:
                if step.id not in done and step.id not in running and all(n in done for n in step.needs):
                    running[step.id] = asyncio.create_task(one(step))
            finished, _ = await asyncio.wait(running.values(), return_when=asyncio.FIRST_COMPLETED)
            for task in finished:
                task.result()
            running = {k: t for k, t in running.items() if not t.done()}
    finally:
        for task in running.values():
            task.cancel()

    decision = done["match"]["decision"]
    status = "completed" if decision == "pay" else "held"
    store.set_status(run_id, status, decision)
    store.log(run_id, "run finished", status=status, worker=worker)
    return status
