import datetime as dt
import json
import re
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Kind = Literal["ship", "keep", "patch", "wait", "drop"]
Team = Literal["backend", "mobile", "web"]
TEAMS: tuple[Team, ...] = ("backend", "mobile", "web")
Days = Annotated[float, Field(ge=0, le=100, allow_inf_nan=False)]
Pct = Annotated[float, Field(ge=0, le=100, allow_inf_nan=False)]
Money = Annotated[float, Field(ge=0, le=1e9, allow_inf_nan=False)]
Name = Annotated[str, Field(min_length=1, max_length=80)]
TYPES = {"number", "string", "boolean", "object", "array", "any"}


def depth(v: Any, room: int) -> bool:
    """Whether lists and objects nest no deeper than `room`."""
    if isinstance(v, (dict, list)):
        return room > 0 and all(depth(x, room - 1) for x in (v.values() if isinstance(v, dict) else v))
    return True


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Build(Strict):
    name: Name
    platform: Name
    version: Annotated[str, Field(pattern=r"^\d{1,4}(\.\d{1,4}){0,3}$")]
    runtime: Annotated[str, Field(max_length=40)] = ""
    stuck: Annotated[int, Field(ge=0, le=10**9)] = 0
    users: Annotated[list[Annotated[int, Field(ge=0, le=10**9)]], Field(min_length=2, max_length=12)]
    reads: dict[str, dict[str, Any]]

    @field_validator("reads")
    @classmethod
    def known_specs(cls, reads: dict) -> dict:
        for endpoint, paths in reads.items():
            for path, want in paths.items():
                where = f"{endpoint} {path}"
                if isinstance(want, str):
                    if want.removesuffix("?") not in TYPES:
                        raise ValueError(f'{where}: "{want}" is not one of {", ".join(sorted(TYPES))}')
                elif not (isinstance(want, dict) and isinstance(want.get("one_of"), list) and want["one_of"]
                          and want.get("unknown", "crash") in ("crash", "skip")):
                    raise ValueError(f'{where}: write a type, or {{"one_of": [...], "unknown": "crash" or "skip"}}')
                if not re.fullmatch(r"[^.\[\]]*(\[\])?(\.[^.\[\]]+(\[\])?)*", path) or not path:
                    raise ValueError(f"{where}: write the path like lines[].kind")
        return reads

    @model_validator(mode="after")
    def stuck_fits(self):
        if self.stuck > self.users[-1]:
            raise ValueError(f"{self.name}: {self.stuck} stuck phones is more than its {self.users[-1]} users now")
        return self


class Change(Strict):
    id: Name
    title: Name
    endpoint: Name
    before: Any
    after: Any
    value_per_week: Money
    loss_per_user_week: Annotated[float, Field(ge=0, le=10_000, allow_inf_nan=False)]
    loses: Annotated[str, Field(max_length=120)] = ""
    work: dict[Team, Days] = {}
    keep_old: dict[Team, Days] = {}
    carry_days: Days = 0.25
    patch_days: Days = 1
    locked: Kind | None = None
    patched_pct: Pct | None = None


class Plan(Strict):
    week_of: Annotated[dt.date, Field(ge=dt.date(2000, 1, 1), le=dt.date(2100, 1, 1))]
    weeks: Annotated[int, Field(ge=1, le=12)] = 8
    limit_pct: Pct = 2
    patch_reach_pct: Pct = 92
    day_cost: Money = 800
    app_value_per_user_week: Annotated[float, Field(ge=0, le=10_000, allow_inf_nan=False)] = 3
    quit_pct: Pct = 15
    free_days: dict[Team, Days]
    builds: Annotated[list[Build], Field(min_length=1, max_length=12)]
    changes: Annotated[list[Change], Field(max_length=8)]

    @model_validator(mode="after")
    def consistent(self):
        try:
            json.dumps(self.model_dump(), default=str, ensure_ascii=False).encode()
        except (UnicodeEncodeError, RecursionError):
            raise ValueError("The text holds a broken character, or is nested too deep") from None
        for what, names in (("app version", [b.name for b in self.builds]), ("change", [c.id for c in self.changes])):
            if twice := next((n for n in names if names.count(n) > 1), None):
                raise ValueError(f'Two entries for the {what} "{twice}"')
        if len({len(b.users) for b in self.builds}) > 1:
            raise ValueError("Every app version needs the same number of weeks of users")
        if not sum(b.users[-1] for b in self.builds):
            raise ValueError("Nobody uses the app in the latest week, so there is no share to work out")
        for c in self.changes:
            if not depth([c.before, c.after], 40):
                raise ValueError(f'"{c.title}": a response is nested more than 40 levels deep')
            if len(json.dumps([c.before, c.after])) > 40_000:
                raise ValueError(f'"{c.title}": the two responses are over 40,000 characters')
        return self
