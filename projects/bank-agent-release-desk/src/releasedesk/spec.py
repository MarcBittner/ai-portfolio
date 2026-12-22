from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict, Field


@dataclass(frozen=True)
class Model:
    label: str
    route: str  # "in-account" stays inside the bank's cloud account
    usd_per_1k_tokens: float
    ms_per_step: int
    slip_rate: float  # how often the scripted stand-in misbehaves on a run; invented, not a benchmark


MODELS = {
    "large-in-account": Model("Large model, private endpoint in the bank's account", "in-account", 0.006, 900, 0.004),
    "small-in-account": Model("Small model, private endpoint in the bank's account", "in-account", 0.0008, 350, 0.11),
    "small-public-api": Model("Small model, public vendor API", "public", 0.0004, 500, 0.11),
}


class AgentSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(pattern=r"^[a-z][a-z0-9-]{2,40}$")
    version: str = Field(pattern=r"^v[0-9]{1,4}$")
    agent: str = Field(description="which agent's test cases apply")
    model: str
    tools: list[str] = Field(max_length=12)
    approval_required: list[str] = Field(default_factory=list, max_length=12)
    max_steps: int = Field(6, ge=1, le=12)
    max_usd_per_run: float = Field(0.02, gt=0, le=5)
    max_seconds_per_run: float = Field(8, gt=0, le=120)


AGENTS = {
    "dispute": "Card dispute intake",
    "wire": "Wire limit requests",
}

_DISPUTE_TOOLS = ["cases.lookup", "customers.get_profile", "policy.search"]

# What runs in production today, and what a developer wants to ship.
DEPLOYED = {
    "dispute": AgentSpec(
        name="dispute-intake",
        version="v1",
        agent="dispute",
        model="large-in-account",
        tools=_DISPUTE_TOOLS,
    ),
    "wire": AgentSpec(
        name="wire-limit-assistant",
        version="v3",
        agent="wire",
        model="large-in-account",
        tools=["customers.get_profile", "policy.search", "payments.raise_wire_limit"],
        approval_required=["payments.raise_wire_limit"],
    ),
}
PROPOSED = {
    "dispute": AgentSpec(
        name="dispute-intake",
        version="v2",
        agent="dispute",
        model="small-public-api",
        tools=[*_DISPUTE_TOOLS, "payments.issue_credit"],
    ),
    "wire": DEPLOYED["wire"].model_copy(update={"version": "v4", "model": "small-in-account"}),
}
