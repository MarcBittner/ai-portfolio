from typing import Annotated

from pydantic import BaseModel, Field, ValidationError, model_validator

from .systems import BUILDS

MAX_SCRIPT = 8000

Id = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,39}$")]


class Requirement(BaseModel):
    id: Id
    text: str = Field(max_length=600)


class Test(BaseModel):
    __test__ = False
    id: Id
    requirement: Id
    title: str = Field(default="", max_length=120)
    script: str = Field(max_length=MAX_SCRIPT)


class Workspace(BaseModel):
    build: str
    requirements: list[Requirement] = Field(min_length=1, max_length=40)
    tests: list[Test] = Field(max_length=60)

    @model_validator(mode="after")
    def consistent(self):
        if self.build not in BUILDS:
            raise ValueError(f"There is no build {self.build[:20]}. Builds: {', '.join(BUILDS)}.")
        for name, items in (("requirement", self.requirements), ("test", self.tests)):
            ids = [i.id for i in items]
            twice = next((i for i in ids if ids.count(i) > 1), None)
            if twice:
                raise ValueError(f"The {name} id {twice} is used twice.")
        known = {r.id for r in self.requirements}
        for t in self.tests:
            if t.requirement not in known:
                raise ValueError(f"Test {t.id} points to requirement {t.requirement}, which is not there.")
        return self


def plain(errors: list[dict]) -> str:
    first = errors[0]
    where = " ".join(str(p) for p in first["loc"] if p not in ("body", "workspace"))
    limit = first.get("ctx", {})
    message = {
        "missing": "is missing.",
        "string_pattern_mismatch": "use up to 40 letters, digits, dots, dashes and underscores.",
        "string_too_long": f"at most {limit.get('max_length')} characters.",
        "too_long": f"at most {limit.get('max_length')} are allowed.",
        "too_short": f"at least {limit.get('min_length')} is needed.",
    }.get(first["type"])
    if message:
        return f"{where} {message}" if first["type"] == "missing" and where else f"{where}: {message}"
    if first["type"] == "value_error":
        return first["msg"].removeprefix("Value error, ")
    return "This is not a workspace saved from this page." + (f" The fault is at: {where}." if where else "")


def load(data) -> dict:
    try:
        return Workspace.model_validate(data).model_dump()
    except ValidationError as e:
        raise ValueError(plain(e.errors())) from None
