from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Slot = Literal["guia", "cp_origen", "cp_destino", "peso"]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=400)]
Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Ident = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{1,39}$")]

OTHER = "otro"
GENERAL = "Atención general"


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Intent(Strict):
    id: Ident
    name: Short
    phrases: list[Text] = Field(min_length=1, max_length=40)
    slots: list[Slot] = Field(default=[], max_length=4)
    action: Literal["answer", "handoff"] = "answer"
    queue: Short = GENERAL
    reply: Text
    facts: list[Text] = Field(default=[], max_length=12)

    @model_validator(mode="after")
    def not_reserved(self):
        if self.id == OTHER:
            raise ValueError(f"'{OTHER}' está reservado para lo que queda fuera del alcance del bot")
        return self


class Design(Strict):
    intents: list[Intent] = Field(min_length=2, max_length=16)
    threshold: float = Field(ge=0.05, le=0.95)
    margin: float = Field(ge=0, le=0.5)
    max_fallbacks: int = Field(ge=0, le=5)
    max_slot_retries: int = Field(ge=0, le=5)
    alert_words: list[Short] = Field(default=[], max_length=40)
    alert_queue: Short = "Casos sensibles"

    @model_validator(mode="after")
    def unique(self):
        ids = [i.id for i in self.intents]
        if len(set(ids)) != len(ids):
            raise ValueError("Hay dos intenciones con la misma clave")
        return self

    def intent(self, intent_id: str) -> Intent | None:
        return next((i for i in self.intents if i.id == intent_id), None)


class Case(Strict):
    """A customer to replay: how they say it each time they must repeat it, and the data they hold."""
    id: Short
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    messages: list[Text] = Field(min_length=1, max_length=8)
    data: dict[Slot, list[Short]] = {}
    intent: Annotated[str, StringConstraints(max_length=40)]
    outcome: Literal["bot", "human"]
    queue: Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)] = ""
    max_turns: int = Field(default=3, ge=1, le=12)
    critical: bool = False


class Settings(Strict):
    volumes: dict[str, Annotated[int, Field(ge=0, le=10_000_000)]] = Field(default={}, max_length=40)
    transfer_cost: float = Field(default=45, ge=0, le=100_000)
    false_cost: float = Field(default=160, ge=0, le=100_000)
    rework_cost: float = Field(default=35, ge=0, le=100_000)
    max_regressions: int = Field(default=1, ge=0, le=50)


class Bundle(Strict):
    published: Design
    draft: Design
    cases: list[Case] = Field(max_length=120)
    settings: Settings = Settings()

    @model_validator(mode="after")
    def unique_cases(self):
        ids = [c.id for c in self.cases]
        if len(set(ids)) != len(ids):
            raise ValueError("Hay dos conversaciones con la misma clave")
        return self
