from typing import Literal

from pydantic import BaseModel, Field

from agent_evals.bench import MAX_CONFIGS, MAX_K, Config

Provider = Literal["auto", "free", "paid", "offline", "ollama", "anthropic", "openrouter"]


class ConfigIn(BaseModel):
    planner: Literal["rule", "llm"] = "rule"
    max_steps: int = Field(default=4, ge=1, le=8)
    descriptions: Literal["terse", "rich"] = "rich"

    def to_config(self) -> Config:
        return Config(self.planner, self.max_steps, self.descriptions)


class RunRequest(BaseModel):
    config: ConfigIn = Field(default_factory=ConfigIn)
    k: int = Field(default=5, ge=1, le=MAX_K)
    seed: int = Field(default=7, ge=0, le=2**31 - 1)
    task_ids: list[str] | None = Field(default=None, max_length=30)
    use_llm: bool = False
    provider: Provider = "auto"
    detail: bool = True


class CompareRequest(BaseModel):
    configs: list[ConfigIn] | None = Field(default=None, max_length=MAX_CONFIGS)
    k: int = Field(default=5, ge=1, le=MAX_K)
    seed: int = Field(default=7, ge=0, le=2**31 - 1)
    task_ids: list[str] | None = Field(default=None, max_length=30)
    sort_by: Literal["pass_k", "success_rate", "traj_f1", "cost", "latency"] = "pass_k"
    use_llm: bool = False
    provider: Provider = "auto"
