"""Write what the playbook does as one JSON line per event, for the page to follow."""

import json
import os

from ansible.plugins.callback import CallbackBase


class CallbackModule(CallbackBase):
    CALLBACK_VERSION = 2.0
    CALLBACK_TYPE = "aggregate"
    CALLBACK_NAME = "events"
    CALLBACK_NEEDS_ENABLED = True

    def _write(self, **event):
        with open(os.environ["ROLLOUT_EVENTS"], "a") as out:
            out.write(json.dumps(event) + "\n")

    def v2_playbook_on_task_start(self, task, is_conditional):
        self._write(event="task", task=task.get_name())

    def _result(self, result, status):
        data = result._result
        self._write(
            event="result", status=status, host=result._host.get_name(), task=result._task.get_name(),
            changed=bool(data.get("changed")), msg=str(data.get("msg", ""))[:300],
            gate={k: data[k] for k in ("verdict", "alerts", "least", "new_requests", "new_failed",
                                       "old_requests", "old_failed") if k in data},
        )

    def v2_runner_on_ok(self, result):
        self._result(result, "ok")

    def v2_runner_on_failed(self, result, ignore_errors=False):
        self._result(result, "failed")
