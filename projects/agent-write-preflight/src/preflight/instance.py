"""The few Table API calls the gate makes, against the sandbox or a real development instance."""
import httpx

from .walk import TooMany


class InstanceError(Exception):
    def __init__(self, status: int, message: str, detail: str = ""):
        super().__init__(f"{message}: {detail}" if detail else message)
        self.status, self.message, self.detail = status, message, detail


class Instance:
    def __init__(self, base_url: str, transport: httpx.BaseTransport | None = None, token: str = "",
                 basic: tuple[str, str] | None = None, timeout: float = 20):
        headers = {"accept": "application/json", "user-agent": "agent-write-preflight"}
        if token:
            headers["authorization"] = f"Bearer {token}"
        self.http = httpx.Client(base_url=base_url, transport=transport, headers=headers, auth=basic, timeout=timeout)

    def _call(self, method: str, path: str, **kw) -> dict | list:
        try:
            r = self.http.request(method, "/api/now/table/" + path, **kw)
        except httpx.TimeoutException as e:
            raise InstanceError(424, "The instance did not answer in time") from e
        except httpx.HTTPError as e:
            raise InstanceError(424, "The instance could not be reached") from e
        try:
            body = r.json()
        except ValueError:
            body = {}
        if r.status_code >= 400 or "result" not in body:
            error = body.get("error") if isinstance(body.get("error"), dict) else {}
            raise InstanceError(r.status_code, error.get("message") or f"The instance answered {r.status_code}",
                                error.get("detail") or "")
        return body["result"]

    def query(self, table: str, query: str, limit: int) -> list[dict]:
        rows = self._call("GET", table, params={"sysparm_query": query, "sysparm_limit": limit + 1})
        if len(rows) > limit:
            raise TooMany
        return rows

    def get(self, table: str, sys_id: str) -> dict | None:
        try:
            return self._call("GET", f"{table}/{sys_id}")
        except InstanceError as e:
            if e.status == 404:
                return None
            raise

    def insert(self, table: str, values: dict) -> dict:
        return self._call("POST", table, json=values)

    def update(self, table: str, sys_id: str, values: dict) -> dict:
        return self._call("PATCH", f"{table}/{sys_id}", json=values)
