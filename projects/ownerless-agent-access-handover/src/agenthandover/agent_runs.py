"""What the agent does: it gets its token and makes the five calls, over HTTP, like any client."""

import secrets
from datetime import UTC, datetime

import httpx

from .data import CALLS, RIGHTS, SERVICES
from .registry import Agent, World


class AgentClient:
    def __init__(self, base_url: str, world: World, agent: Agent, http: httpx.Client) -> None:
        self.base_url, self.world, self.agent, self.http = base_url, world, agent, http

    def request_token(self, secret: str | None = None) -> httpx.Response:
        return self.http.post(
            f"{self.base_url}/oauth/token",
            data={"grant_type": "client_credentials", "scope": " ".join(self.agent.asks_for)},
            auth=(self.agent.client_id, secret or self.agent.secret),
        )

    def fetch_token(self) -> None:
        answer = self.request_token()
        answer.raise_for_status()
        body = answer.json()
        self.agent.held_token = body["access_token"]
        self.agent.held_claims = {
            "rights": body["scope"].split(),
            "expires": self.world.tokens[body["access_token"]].expires_at,
        }

    def renew_secret(self) -> None:
        self.agent.secret = secrets.token_urlsafe(24)

    def withdraw_token(self) -> None:
        self.http.post(
            f"{self.base_url}/oauth/revoke",
            data={"token": self.agent.held_token},
            auth=(self.agent.client_id, self.agent.secret),
        ).raise_for_status()

    def call(self, index: int, token: str) -> dict:
        title, service, right, method, path = CALLS[index]
        answer = self.http.request(
            method,
            f"{self.base_url}/svc/{service}{path}",
            headers={"Authorization": f"Bearer {token}"},
        )
        if answer.status_code == 200:
            reason = f"{answer.json()['done']} The token carries the right to {RIGHTS[right]}."
        elif answer.status_code == 403:
            reason = f"The token does not carry the right to {RIGHTS[right]}."
        elif answer.status_code == 401:
            reason = self._why_inactive(token)
        else:
            answer.raise_for_status()
            raise RuntimeError(f"unexpected status {answer.status_code}")
        return _result(title, SERVICES[service], answer, reason, right=right)

    def _why_inactive(self, token: str) -> str:
        record = self.world.tokens[token]
        said = "The sign-in server says this token is no longer good."
        if record.withdrawn:
            return f"{said} It was withdrawn when the agent was paused."
        return f"{said} It has run out."

    def run(self, label: str, same_token: bool, extra: list[dict]) -> None:
        self.agent.runs.append({
            "label": label,
            "time": datetime.now(UTC).strftime("%H:%M UTC"),
            "same_token_as_before": same_token,
            "calls": [self.call(i, self.agent.held_token) for i in range(len(CALLS))],
            "extra": extra,
        })

    def try_new_token_while_paused(self) -> dict:
        answer = self.request_token()
        return _result("The agent asks for a new token", "Sign-in server", answer,
                       "No new token is given to a paused agent.")

    def try_old_secret(self, old_secret: str) -> dict:
        answer = self.request_token(old_secret)
        return _result("The former owner's copy of the agent's password", "Sign-in server",
                       answer, "The password was changed at the handover.")


def _result(title: str, service: str, answer: httpx.Response, reason: str, **more) -> dict:
    return {"title": title, "service": service, "status": answer.status_code,
            "allowed": answer.status_code == 200, "reason": reason, **more}


def allowed_count(run: dict) -> int:
    return sum(call["allowed"] for call in run["calls"])
