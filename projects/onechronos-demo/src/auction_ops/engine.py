"""Temporal engine: a real dev server, one worker that can be killed and restarted, and history-derived progress."""

from __future__ import annotations

import asyncio
import contextlib
import math
import os
import time
from datetime import timedelta

from temporalio import activity
from temporalio.client import Client, WorkflowExecutionStatus
from temporalio.exceptions import ApplicationError
from temporalio.testing import WorkflowEnvironment
from temporalio.worker import Worker

from .failover_workflow import FailoverWorkflow
from .gate import ACTIONS, APPROVAL_STEP
from .venue import CYCLE_PERIOD_S, STANDBY, Board

TASK_QUEUE = "auction-failover"


class Engine:
    def __init__(self, board: Board, step_delay_s: float | None = None) -> None:
        self.board = board
        self.step_delay_s = float(os.environ.get("STEP_DELAY_S", "1.0")) if step_delay_s is None else step_delay_s
        self.env: WorkflowEnvironment | None = None
        self.client: Client | None = None
        self.error: str | None = None
        self.worker: Worker | None = None
        self.worker_task: asyncio.Task | None = None
        self.generation = 0
        self.ledger: list[dict] = []
        self.crashed: set[str] = set()
        self._kill_tasks: set[asyncio.Task] = set()

    async def start(self) -> None:
        try:
            address = os.environ.get("TEMPORAL_ADDRESS")
            if address:
                self.client = await Client.connect(address)
            else:
                self.env = await WorkflowEnvironment.start_local(download_dest_dir=os.environ.get("TEMPORAL_DEV_DIR"))
                self.client = self.env.client
            await self.start_worker()
        except Exception as exc:
            self.error = f"{type(exc).__name__}: {exc}"

    async def stop(self) -> None:
        await self.kill_worker()
        if self.env:
            await self.env.shutdown()
            self.env = None

    @property
    def ready(self) -> bool:
        return self.client is not None and self.error is None

    @property
    def worker_state(self) -> str:
        if self.worker is not None:
            return "running"
        return "stopping" if self._kill_tasks else "stopped"

    @property
    def worker_label(self) -> str:
        return f"worker-{self.generation}"

    async def start_worker(self) -> bool:
        if self.worker is not None or self.client is None:
            return False
        self.generation += 1
        self.worker = Worker(
            self.client, task_queue=TASK_QUEUE, workflows=[FailoverWorkflow], activities=[self.run_step],
            graceful_shutdown_timeout=timedelta(seconds=15),
        )
        self.worker_task = asyncio.create_task(self.worker.run())
        return True

    async def kill_worker(self) -> bool:
        worker, task = self.worker, self.worker_task
        if worker is None:
            return False
        self.worker = self.worker_task = None
        stopper = asyncio.current_task()
        if stopper is not None:
            self._kill_tasks.add(stopper)
        try:
            await worker.shutdown()
            if task is not None:
                with contextlib.suppress(Exception):
                    await task
        finally:
            if stopper is not None:
                self._kill_tasks.discard(stopper)
        return True

    def schedule_kill(self) -> None:
        task = asyncio.create_task(self.kill_worker())
        self._kill_tasks.add(task)
        task.add_done_callback(self._kill_tasks.discard)

    @activity.defn(name="run_step")
    async def run_step(self, p: dict) -> dict:
        step, drill_id = p["step"], p["drill_id"]
        attempt = activity.info().attempt
        worker = self.worker_label
        if step in ("verify_replica_lag", "promote_cloud_standby") and p["lag_s"] > p["rpo_limit_s"]:
            raise ApplicationError(
                f"{step} refused: standby lag {p['lag_s']}s exceeds the {p['rpo_limit_s']}s data-loss limit",
                non_retryable=True,
            )
        if p.get("crash_at") == step and drill_id not in self.crashed:
            self.crashed.add(drill_id)
            self.schedule_kill()
        await asyncio.sleep(self.step_delay_s)
        self._apply(step)
        self.ledger.append({"drill_id": drill_id, "step": step, "attempt": attempt, "worker": worker,
                            "at": time.strftime("%H:%M:%S", time.gmtime())})
        return {"step": step, "simulated_s": ACTIONS[step][1], "attempt": attempt, "worker": worker}

    def _apply(self, step: str) -> None:
        board = self.board
        if step == "quiesce_at_cycle_boundary":
            board.paused = True
        elif step == "promote_cloud_standby":
            board.promoted = True
        elif step == "cutover_dns":
            board.node = STANDBY
        elif step == "resume_auctions":
            board.paused = False
        elif step == "rollback_release":
            board.release_ok = True

    async def reset(self) -> None:
        await self.kill_worker()
        self.ledger.clear()
        self.crashed.clear()
        self.generation = 0
        await self.start_worker()

    async def start_drill(self, drill: dict) -> None:
        sig = drill["signals"]
        await self.client.start_workflow(
            FailoverWorkflow.run,
            {"drill_id": drill["id"], "steps": drill["run_steps"], "lag_s": sig["db_replica_lag_s"],
             "rpo_limit_s": sig["rpo_limit_s"], "crash_at": drill.get("crash_at")},
            id=f"drill-{drill['id']}", task_queue=TASK_QUEUE,
        )

    async def signal_approval(self, drill_id: str, approver: str, approve: bool) -> None:
        handle = self.client.get_workflow_handle(f"drill-{drill_id}")
        await handle.signal(FailoverWorkflow.approval, {"approver": approver, "approve": approve})

    async def progress(self, drill: dict) -> dict:
        handle = self.client.get_workflow_handle(f"drill-{drill['id']}")
        desc = await handle.describe()
        history = await handle.fetch_history()
        scheduled, done, signaled, attempts = {}, [], False, 0
        for ev in history.events:
            kind = ev.WhichOneof("attributes")
            if kind == "activity_task_scheduled_event_attributes":
                scheduled[ev.event_id] = ev.activity_task_scheduled_event_attributes.activity_id
            elif kind == "activity_task_completed_event_attributes":
                done.append(scheduled[ev.activity_task_completed_event_attributes.scheduled_event_id])
            elif kind == "activity_task_started_event_attributes":
                attempts += 1
            elif kind == "workflow_execution_signaled_event_attributes":
                signaled = True
        steps = drill["run_steps"]
        result = None
        if desc.status == WorkflowExecutionStatus.COMPLETED:
            result = await handle.result()
            state = result["state"]
        elif desc.status == WorkflowExecutionStatus.RUNNING:
            pending = next((s for s in steps if s not in done), None)
            if pending == APPROVAL_STEP and not signaled:
                state = "awaiting_approval"
            elif self.worker is None:
                state = "stalled_no_worker"
            else:
                state = "running"
        else:
            state = "failed"
        wall = None
        if desc.close_time:
            wall = round((desc.close_time - desc.start_time).total_seconds(), 1)
        ledger = [e for e in self.ledger if e["drill_id"] == drill["id"]]
        by_step = {e["step"]: e for e in ledger}
        timeline = []
        for step in steps:
            if step in done:
                st = "done"
            elif result and result.get("failed_step") == step:
                st = "refused"
            elif step == next((s for s in steps if s not in done), None) and state in ("running", "stalled_no_worker"):
                st = "running"
            elif step == APPROVAL_STEP and state == "awaiting_approval":
                st = "awaiting_approval"
            else:
                st = "pending"
            timeline.append({"step": step, "action": ACTIONS[step][0], "simulated_s": ACTIONS[step][1], "state": st,
                             "worker": by_step.get(step, {}).get("worker"), "attempt": by_step.get(step, {}).get("attempt")})
        return {"state": state, "completed_steps": done, "timeline": timeline, "result": result, "wall_s": wall,
                "workflow_id": f"drill-{drill['id']}", "history_events": len(history.events), "activity_starts": attempts,
                "ledger": ledger}

    def evidence_numbers(self, drill: dict, progress: dict) -> dict | None:
        result = progress.get("result")
        if not result or result["state"] != "completed":
            return None
        rto = sum(s["simulated_s"] for s in result["steps"])
        promoted = any(s["step"] == "promote_cloud_standby" for s in result["steps"])
        lag = drill["signals"]["db_replica_lag_s"] if promoted else 0
        return {"rto_s": rto, "data_loss_s": lag, "data_loss_cycles": math.ceil(lag / CYCLE_PERIOD_S) if lag else 0,
                "wall_s": progress["wall_s"], "workers": sorted({s["worker"] for s in result["steps"]})}
