"""Write each result as one JSON line, so the page can show the run server by server.

With DUPFIX_BREAK_AFTER=stop the run is killed right after the first copy is stopped.
"""

import json
import os
import signal

from ansible.plugins.callback import CallbackBase

KEEP = ("ansible_facts", "copies", "data", "folders", "memory", "disk", "missing", "records", "msg")


class CallbackModule(CallbackBase):
    CALLBACK_VERSION = 2.0
    CALLBACK_TYPE = "aggregate"
    CALLBACK_NAME = "progress"
    CALLBACK_NEEDS_ENABLED = True

    def _write(self, event):
        path = os.environ.get("DUPFIX_EVENTS")
        if path:
            with open(path, "a") as out:
                out.write(json.dumps(event, default=str) + "\n")

    def _result(self, result, status):
        data = result._result
        item = data.get("item")
        if isinstance(item, dict) and "item" in item:  # a loop over an earlier loop's results
            item = item["item"]
        action = result._task.action.rsplit(".", 1)[-1]
        self._write({"type": "result", "host": result._host.get_name(), "task": action,
                     "status": status, "changed": bool(data.get("changed")), "item": item,
                     **{key: data[key] for key in KEEP if key in data}})
        return action

    def v2_playbook_on_task_start(self, task, is_conditional):
        self._write({"type": "task", "name": task.get_name()})

    def v2_runner_on_start(self, host, task):
        self._write({"type": "start", "host": host.get_name(), "task": task.get_name()})

    def v2_runner_on_ok(self, result):
        if "results" not in result._result:
            self._result(result, "ok")

    def v2_runner_item_on_ok(self, result):
        action = self._result(result, "ok")
        if action == "stop_copy" and result._result.get("changed") and os.environ.get("DUPFIX_BREAK_AFTER") == "stop":
            self._write({"type": "broken", "host": result._host.get_name()})
            os.killpg(0, signal.SIGKILL)

    def v2_runner_on_failed(self, result, ignore_errors=False):
        if "results" not in result._result:
            self._result(result, "failed")

    def v2_runner_item_on_failed(self, result):
        self._result(result, "failed")

    def v2_runner_on_unreachable(self, result):
        self._result(result, "failed")

    def v2_playbook_on_stats(self, stats):
        for host in sorted(stats.processed):
            self._write({"type": "recap", "host": host, **stats.summarize(host)})
