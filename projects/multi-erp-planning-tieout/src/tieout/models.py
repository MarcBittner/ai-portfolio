"""What a browser may send. The server keeps nothing between two requests."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

Source = Literal["ibmi", "sap", "jde", "jde_mix"]
Shipping = Literal["ibmi", "sap", "jde"]
Code = Annotated[str, Field(min_length=1, max_length=40)]

MAX_TEXT = 300_000


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Manifest(Strict):
    file: str = Field(default="pasted text", max_length=120)
    rows: int = Field(ge=0, le=100_000)
    qty: int = Field(ge=-(10**12), le=10**12)
    amount: int = Field(ge=-(10**14), le=10**14)
    sha256: str = Field(default="", max_length=64)


class MapItem(Strict):
    kind: Literal["map_item"] = "map_item"
    source: Shipping
    item: Code
    sku: Code


class LeaveOut(Strict):
    kind: Literal["leave_out"] = "leave_out"
    source: Shipping
    item: Code
    reason: str = Field(min_length=3, max_length=160)


class SetPack(Strict):
    kind: Literal["set_pack"] = "set_pack"
    source: Literal["ibmi", "sap"]
    item: Code
    unit: Code
    eaches: int = Field(ge=1, le=10_000)
    confirmed: bool = False


class MapCustomer(Strict):
    kind: Literal["map_customer"] = "map_customer"
    source: Shipping
    customer: Code
    key: Code


class MixBasis(Strict):
    kind: Literal["mix_basis"] = "mix_basis"
    customer: Code
    family: Code
    basis: Literal["recorded", "channel", "all"]


Decision = Annotated[MapItem | LeaveOut | SetPack | MapCustomer | MixBasis, Field(discriminator="kind")]


class SentFile(Strict):
    text: str = Field(max_length=MAX_TEXT)
    manifest: Manifest


class State(Strict):
    calendar: Literal["fiscal", "month"] = "fiscal"
    decisions: list[Decision] = Field(default_factory=list, max_length=200)
    files: dict[Source, SentFile] = Field(default_factory=dict)


class RunRequest(Strict):
    state: State = State()
    tolerance: float = Field(default=1.0, ge=0, le=100, allow_inf_nan=False)


class TraceRequest(RunRequest):
    sku: Code
    period: Code
    source: Shipping | None = None
    customer: Code | None = None


class LandRequest(Strict):
    source: Source
    text: str = Field(max_length=MAX_TEXT)
    manifest: Manifest


class ManifestRequest(Strict):
    source: Source
    text: str = Field(max_length=MAX_TEXT)
