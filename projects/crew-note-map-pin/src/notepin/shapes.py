"""What passes between the readers, the solver and the page."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Way = Literal["north", "northeast", "east", "southeast", "south", "southwest", "west", "northwest",
              "upstream", "downstream"]
Side = Literal["left", "right", "north", "northeast", "east", "southeast", "south", "southwest", "west", "northwest"]
Status = Literal["washed out", "water over the road", "blocked", "damaged", "no power", "working", "not stated"]
Kind = Literal["phone", "distance", "direction", "road", "bank", "near", "ordinal", "marker", "type"]
Short = Field(max_length=80)


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Anchor(Strict):
    """What a distance or direction is measured from: assets (more than one when the note is vague), a line, or the phone."""

    name: str = Short
    ids: list[str] = Field(default=[], max_length=400)
    line: str | None = Field(default=None, max_length=80)
    phone: bool = False


class Clause(Strict):
    kind: Kind
    quote: str = Field(default="", max_length=200)
    source: Literal["both", "rules", "model", "phone"] = "rules"
    metres: float | None = Field(default=None, ge=0, le=100_000)
    way: Way | None = None
    anchor: Anchor | None = None
    line: str | None = Field(default=None, max_length=80)
    side: Side | None = None
    n: int | None = Field(default=None, ge=1, le=20)
    ids: list[str] = Field(default=[], max_length=400)
    word: str | None = Field(default=None, max_length=80)


class Reading(Strict):
    status: Status = "not stated"
    clauses: list[Clause] = Field(default=[], max_length=16)
    ignored: list[str] = Field(default=[], max_length=16)
    reader: Literal["rules", "model"] = "rules"
    label: str = Field(default="Fixed rules", max_length=80)
    why: str = Field(default="", max_length=200)


class Fix(Strict):
    """The phone's position. `accuracy` is the radius the phone reports, `age` its seconds before the note."""

    lon: float = Field(ge=-180, le=180)
    lat: float = Field(ge=-90, le=90)
    accuracy: float = Field(ge=1, le=5000)
    age: float = Field(default=0, ge=0, le=86_400)


class Settings(Strict):
    gap: float = Field(default=40, ge=0, le=300)
    distance_pct: float = Field(default=25, ge=0, le=60)
    standoff: float = Field(default=75, ge=0, le=500)
    words_first: bool = False


class Answer(Strict):
    """What a person said. `value` is None for "cannot say"."""

    key: Literal["road", "bank", "type", "which", "confirm"]
    value: str | None = Field(default=None, max_length=80)
