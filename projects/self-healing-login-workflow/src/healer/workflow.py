"""The recorded workflow. Secret values are named, never stored: the runner resolves them as it types."""

from __future__ import annotations

from pydantic import BaseModel


class Step(BaseModel):
    id: str
    action: str  # fill | click
    selector: str
    intent: str
    value: str | None = None  # placeholder such as {{secret:password}}
    sensitive: bool = False  # changes something at the vendor; a repair here needs a person


WORKFLOW = [
    Step(id="email", action="fill", selector="#email", intent="Work email field", value="{{secret:username}}"),
    Step(id="password", action="fill", selector="#password", intent="Password field", value="{{secret:password}}"),
    Step(id="sign-in", action="click", selector="#sign-in", intent="Sign in button"),
    Step(id="code", action="fill", selector="#otp", intent="One-time code field", value="{{secret:otp}}"),
    Step(id="verify", action="click", selector="#verify", intent="Verify code button"),
    Step(id="new-password", action="fill", selector="#new-password", intent="New password field",
         value="{{secret:new_password}}"),
    Step(id="rotate", action="click", selector="#rotate", intent="Rotate password button", sensitive=True),
]


def resolve(value: str, secrets: dict[str, str]) -> str:
    return secrets[value.removeprefix("{{secret:").removesuffix("}}")]
