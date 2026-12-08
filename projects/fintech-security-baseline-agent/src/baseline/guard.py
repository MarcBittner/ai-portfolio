"""Scope, read-only, budget and kill-switch enforcement. Every tool call passes through here."""

import threading
from dataclasses import dataclass, field

from baseline import estate

DEFAULT_SCOPE = frozenset({estate.PROD, estate.CORP})
DEFAULT_BUDGET = 40


class Blocked(Exception):
    def __init__(self, code: str, reason: str):
        super().__init__(reason)
        self.code, self.reason = code, reason


class Killed(Exception):
    pass


@dataclass
class Guard:
    scope: frozenset = DEFAULT_SCOPE
    budget: int = DEFAULT_BUDGET
    calls: int = 0
    audit: list = field(default_factory=list)
    kill: threading.Event = field(default_factory=threading.Event)

    def authorize(self, tool: str, account: str) -> None:
        verdict = "allowed"
        try:
            if self.kill.is_set():
                raise Killed("kill switch is set")
            if tool in estate.WRITE_TOOLS:
                raise Blocked("read_only", f"{tool} changes state; this agent is read-only and only proposes fixes")
            if tool not in estate.READ_TOOLS:
                raise Blocked("unknown_tool", f"{tool} is not a registered tool")
            if account not in self.scope:
                raise Blocked("out_of_scope", f"{account} is outside the authorised scope "
                                              f"({', '.join(sorted(self.scope))})")
            if account not in estate.READ_TOOLS[tool]:
                raise Blocked("wrong_account", f"{tool} does not serve {account}")
            if self.calls >= self.budget:
                raise Blocked("budget", f"tool-call budget of {self.budget} used up")
            self.calls += 1
        except Blocked as e:
            verdict = f"blocked:{e.code}"
            raise
        except Killed:
            verdict = "killed"
            raise
        finally:
            self.audit.append({"tool": tool, "account": account, "verdict": verdict})
