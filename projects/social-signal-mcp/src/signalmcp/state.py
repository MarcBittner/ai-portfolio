"""Process-wide store shared by the HTTP API, the MCP server and the agent."""

from signalmcp.store import Store, seeded


class _State:
    def __init__(self) -> None:
        self.store: Store = seeded()
        self.burst_applied = False

    def reset(self) -> None:
        self.store = seeded()
        self.burst_applied = False


STATE = _State()
