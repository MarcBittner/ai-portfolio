"""Writes an entry into the client's system so that it is there once, and says what happened."""

import httpx

ANSWER_WITHIN = 0.4


class Agent:
    def __init__(self, url: str, run: str):
        self.run = run
        self.http = httpx.Client(base_url=f"{url}/runs/{run}", timeout=10, trust_env=False)

    def read(self, key: str) -> list[dict]:
        response = self.http.get("/entries", params={"request_key": key})
        response.raise_for_status()
        return response.json()

    def enter(self, key: str, fields: dict) -> str:
        body = {"request_key": key, "fields": fields}
        # Read first: the broker may have sent the same request before.
        rows = self.read(key)
        if rows and rows[0]["fields"] == fields:
            return "already there"
        for _ in range(2):
            try:
                if rows:
                    self.http.put(f"/entries/{rows[0]['id']}", json=body, timeout=ANSWER_WITHIN).raise_for_status()
                    return "changed"
                self.http.post("/entries", json=body, timeout=ANSWER_WITHIN).raise_for_status()
                return "entered"
            except httpx.ReadTimeout:
                # No answer is not "not saved": read back before sending anything again.
                rows = self.read(key)
                if rows and rows[0]["fields"] == fields:
                    return "saved, answer came too late"
        raise httpx.ReadTimeout("the client system did not take the entry")

    def totals(self) -> dict:
        return self.http.get("/totals").json()

    def drop(self) -> None:
        self.http.delete("")

    def close(self) -> None:
        self.http.close()
