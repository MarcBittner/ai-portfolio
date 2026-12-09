"""The only way the agent reads data. Every call is bound to the signal's tenant before it runs."""


class TenantViolation(Exception):
    pass


class Toolbox:
    def __init__(self, tenant: str, events: list[dict]):
        self.tenant = tenant
        self._events = events
        self.calls: list[dict] = []

    def query(self, tool: str, question: str, tenant: str | None = None, **match) -> list[dict]:
        if tenant is not None and tenant != self.tenant:
            self.calls.append({"tool": tool, "question": question, "refused": f"signal belongs to {self.tenant}, asked for {tenant}", "returned": []})
            raise TenantViolation(tenant)
        source = match.pop("source", None)
        rows = [e for e in self._events
                if e["tenant"] == self.tenant
                and (source is None or e["source"] == source)
                and all(e.get(k) == v or e["attrs"].get(k) == v for k, v in match.items())]
        self.calls.append({"tool": tool, "question": question, "returned": [e["id"] for e in rows]})
        return rows
