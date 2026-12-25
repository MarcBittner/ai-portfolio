"""Stand-in for the endpoint, identity and mail APIs. Writes need a permit for that action and target."""

from .evidence import ACCOUNT

INITIAL = {("remove_extension", "ext-tabnote"), ("reset_password", ACCOUNT), ("remove_factor", "factor-phone-2"),
           ("revoke_grant", "grant-mailsync"), ("revoke_sessions", ACCOUNT), ("delete_rule", "rule-ext")}


class Timeout(Exception):
    pass


class Tenant:
    def __init__(self, faults=None):
        self.live = set(INITIAL)
        # One fault per attempt, consumed in order: "lost" never arrived, "applied_no_reply" did,
        # "ignored" was accepted but changed nothing.
        default = {"delete_rule": ["lost"]}
        self.faults = {k: list(v) for k, v in (default if faults is None else faults).items()}
        self.writes = []

    def present(self, action, target):
        return (action, target) in self.live

    def write(self, action, target, permit):
        if permit != (action, target):
            raise PermissionError(f"no permit for {action} on {target}")
        self.writes.append((action, target))
        fault = self.faults[action].pop(0) if self.faults.get(action) else None
        if fault not in ("lost", "ignored"):
            self.live.discard((action, target))
        if fault in ("lost", "applied_no_reply"):
            raise Timeout(action)
