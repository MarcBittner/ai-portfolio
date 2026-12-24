"""Runs the state machine file itself, for the part of Amazon States Language that file uses.

A field this runner does not know is refused when the file is loaded. Two known things are done
in a simpler way: waits between tries are recorded, not slept, and TimeoutSeconds is not enforced,
because the steps run in this process.
"""

from collections.abc import Callable
from dataclasses import dataclass

KNOWN = {
    "Task": {"Type", "Resource", "Parameters", "TimeoutSeconds", "ResultPath", "Retry", "Catch", "Next"},
    "Choice": {"Type", "Choices", "Default"},
    "Succeed": {"Type"},
    "Fail": {"Type", "Error", "Cause"},
}
PARTS = {
    "Retry": {"ErrorEquals", "IntervalSeconds", "MaxAttempts", "BackoffRate"},
    "Catch": {"ErrorEquals", "ResultPath", "Next"},
    "Choices": {"Variable", "StringEquals", "Next"},
}
WAIT_FOR_TOKEN = "arn:aws:states:::lambda:invoke.waitForTaskToken"


class StepError(Exception):
    def __init__(self, name: str, message: str):
        super().__init__(message)
        self.name = name


class Stopped(Exception):
    """The run was replaced by a newer one while it was working."""


@dataclass
class End:
    state: str
    how: str  # WAITING, SUCCEEDED or FAILED
    failed_at: str | None = None


def _path(data: dict, path: str):
    for part in path.removeprefix("$.").split("."):
        data = data[part]
    return data


class Machine:
    def __init__(self, definition: dict):
        self._refuse("the file", "field", set(definition) - {"Comment", "StartAt", "States"})
        self.states = definition["States"]
        self.start = definition["StartAt"]
        for name, state in self.states.items():
            extra = set(state) - KNOWN.get(state["Type"], set())
            if extra or state["Type"] not in KNOWN:
                raise ValueError(f"{name}: this runner does not carry out {state['Type']} {sorted(extra)}")
            for part, known in PARTS.items():
                for rule in state.get(part, []):
                    self._refuse(name, part, set(rule) - known)
            targets = [state.get("Next"), state.get("Default")]
            targets += [c["Next"] for c in state.get("Choices", []) + state.get("Catch", [])]
            for target in filter(None, targets):
                if target not in self.states:
                    raise ValueError(f"{name} leads to {target}, which does not exist")

    @staticmethod
    def _refuse(where: str, part: str, extra: set):
        if extra:
            raise ValueError(f"{where}: this runner does not carry out {part} {sorted(extra)}")

    def function(self, name: str) -> str:
        state = self.states[name]
        ref = state["Parameters"]["FunctionName"] if state["Resource"] == WAIT_FOR_TOKEN else state["Resource"]
        return ref.removeprefix("${").removesuffix("}")

    def run(self, data: dict, name: str, invoke: Callable, checkpoint: Callable, record: Callable) -> End:
        """invoke(function, state, data, attempt) does the work. checkpoint(state, data) saves the position
        and raises Stopped when the run is no longer the current one."""
        while True:
            checkpoint(name, data)
            state = self.states[name]
            kind = state["Type"]
            if kind == "Succeed":
                return End(name, "SUCCEEDED")
            if kind == "Fail":
                return End(name, "FAILED", data.get("failure", {}).get("State"))
            if kind == "Choice":
                name = self._choose(state, data)
                continue
            try:
                result = self._try(name, state, data, invoke, record)
            except StepError as error:
                name = self._caught(name, state, data, error)
                continue
            if state["Resource"] == WAIT_FOR_TOKEN:
                return End(name, "WAITING")
            self._put(state, data, result)
            name = state["Next"]

    def answer(self, data: dict, name: str, result) -> str:
        """Put the answer that came back with a task token in place and return the next state."""
        self._put(self.states[name], data, result)
        return self.states[name]["Next"]

    def _try(self, name, state, data, invoke, record):
        used = [0] * len(state.get("Retry", []))
        attempt = 1
        while True:
            try:
                result = invoke(self.function(name), name, data, attempt)
            except StepError as error:
                wait = self._wait(state, used, error)
                record(name, attempt, error, wait)
                if wait is None:
                    raise
                attempt += 1
                continue
            record(name, attempt, None, None)
            return result

    @staticmethod
    def _wait(state, used, error) -> float | None:
        for i, rule in enumerate(state.get("Retry", [])):
            if error.name in rule["ErrorEquals"] or "States.ALL" in rule["ErrorEquals"]:
                if used[i] >= rule.get("MaxAttempts", 3):
                    return None
                used[i] += 1
                return rule.get("IntervalSeconds", 1) * rule.get("BackoffRate", 2) ** (used[i] - 1)
        return None

    @staticmethod
    def _caught(name, state, data, error) -> str:
        for rule in state.get("Catch", []):
            if error.name in rule["ErrorEquals"] or "States.ALL" in rule["ErrorEquals"]:
                failure = {"Error": error.name, "Cause": str(error), "State": name}
                data[rule["ResultPath"].removeprefix("$.")] = failure
                return rule["Next"]
        raise error

    @staticmethod
    def _choose(state, data) -> str:
        for choice in state["Choices"]:
            if _path(data, choice["Variable"]) == choice["StringEquals"]:
                return choice["Next"]
        return state["Default"]

    @staticmethod
    def _put(state, data, result):
        data[state["ResultPath"].removeprefix("$.")] = result
