from __future__ import annotations

from datetime import timedelta

from temporalio import workflow
from temporalio.common import RetryPolicy
from temporalio.exceptions import ActivityError

APPROVAL_STEP = "cutover_dns"


@workflow.defn(name="FailoverWorkflow")
class FailoverWorkflow:
    def __init__(self) -> None:
        self._decision: dict | None = None

    @workflow.signal
    def approval(self, decision: dict) -> None:
        self._decision = decision

    @workflow.run
    async def run(self, params: dict) -> dict:
        done: list[dict] = []
        for step in params["steps"]:
            if step == APPROVAL_STEP:
                await workflow.wait_condition(lambda: self._decision is not None)
                if not self._decision["approve"]:
                    return {"state": "rejected", "by": self._decision["approver"], "steps": done}
            try:
                result = await workflow.execute_activity(
                    "run_step",
                    {"drill_id": params["drill_id"], "step": step, "lag_s": params["lag_s"],
                     "rpo_limit_s": params["rpo_limit_s"], "crash_at": params.get("crash_at")},
                    activity_id=step,
                    start_to_close_timeout=timedelta(seconds=60),
                    retry_policy=RetryPolicy(maximum_attempts=3, initial_interval=timedelta(seconds=1)),
                )
            except ActivityError as err:
                return {"state": "halted", "failed_step": step, "reason": str(err.cause), "steps": done}
            done.append(result)
        return {"state": "completed", "steps": done}
