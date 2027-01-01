"""Ansible callback: one JSON line per task result, so the page can follow a playbook live."""

import json
import os
import time

from ansible.plugins.callback import CallbackBase


class CallbackModule(CallbackBase):
    CALLBACK_VERSION = 2.0
    CALLBACK_TYPE = "stdout"
    CALLBACK_NAME = "drill_events"

    def emit(self, **event):
        with open(os.environ["DRILL_EVENTS"], "a") as out:
            out.write(json.dumps({"at": time.time(), **event}) + "\n")

    def v2_playbook_on_task_start(self, task, is_conditional):
        self.emit(task=task.get_name(), status="running")

    def result(self, result, status):
        r = result._result
        parts = [r.get("stdout"), r.get("stderr"), r.get("msg") or r.get("skip_reason")]
        text = "\n".join(str(p) for p in parts if p)
        # A database client prints the whole statement before its error; the error is the news.
        errors = [line for line in str(r.get("stderr") or "").splitlines() if line.startswith("ERROR")]
        if errors:
            text = errors[0]
        if not text and "dest" in r:
            text = f"{r['dest']} {'written' if r.get('changed') else 'already as wanted'}"
        self.emit(task=result._task.get_name(), status=status, changed=bool(r.get("changed")), log=text[-700:])

    def v2_runner_on_ok(self, result):
        self.result(result, "ok")

    def v2_runner_on_skipped(self, result):
        self.result(result, "skipped")

    def v2_runner_on_failed(self, result, ignore_errors=False):
        self.result(result, "failed")
