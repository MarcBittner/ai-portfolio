from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Kind = Literal["title", "merge", "refresh", "citation", "fix", "new", "groundwork"]
TEAMS = ("dev", "content", "claims")
Hours = Annotated[float, Field(ge=0, le=2000, allow_inf_nan=False)]
Clicks = Annotated[float, Field(ge=0, le=1e9, allow_inf_nan=False)]
Weeks = Annotated[list[Clicks], Field(max_length=60)]
Text = Annotated[str, Field(max_length=300)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Host(Strict):
    host: Text
    label: Annotated[str, Field(max_length=40)] = ""
    visit_value: Annotated[float, Field(ge=0, le=10000, allow_inf_nan=False)] = 0.05
    sells: bool = False


class Settings(Strict):
    dev: Hours = 40
    content: Hours = 40
    claims: Hours = 10
    brand_terms: Annotated[list[Annotated[str, Field(max_length=60)]], Field(max_length=30)] = []
    hosts: Annotated[list[Host], Field(max_length=20)] = []
    citation_value: Annotated[float, Field(ge=0, le=1000, allow_inf_nan=False)] = 4
    hour_cost: Annotated[float, Field(ge=0, le=1000, allow_inf_nan=False)] = 70
    small_value: Annotated[float, Field(ge=0, le=1e6, allow_inf_nan=False)] = 150


class Request(Strict):
    id: Annotated[str, Field(min_length=1, max_length=12, pattern=r"^[A-Za-z0-9-]+$")]
    title: Annotated[str, Field(min_length=1, max_length=160)]
    kind: Kind
    asked_by: Annotated[str, Field(max_length=80)] = ""
    asked_clicks: Clicks = 0
    pages: Annotated[list[Text], Field(max_length=50)] = []
    queries: Annotated[list[Text], Field(max_length=50)] = []
    searches: Clicks = 0
    ai_answer: bool = False
    places: Annotated[float, Field(ge=0, le=5, allow_inf_nan=False)] = 2
    dev: Hours = 0
    content: Hours = 0
    wording: Annotated[str, Field(max_length=2000)] = ""
    needs: Annotated[list[Annotated[str, Field(max_length=12)]], Field(max_length=10)] = []
    pinned: bool = False

    @field_validator("title")
    @classmethod
    def not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("A request needs a title")
        return v.strip()


class Result(Strict):
    id: Annotated[str, Field(min_length=1, max_length=12)]
    title: Annotated[str, Field(min_length=1, max_length=160)]
    kind: Kind
    expected: Clicks
    changed_before: Weeks
    changed_after: Weeks
    untouched_before: Weeks
    untouched_after: Weeks
    brand_before: Weeks = []
    brand_after: Weeks = []
    counted: bool = False


class Workspace(Strict):
    export: Annotated[str, Field(max_length=1_500_000)]
    settings: Settings
    requests: Annotated[list[Request], Field(max_length=40)]
    results: Annotated[list[Result], Field(max_length=40)] = []

    @model_validator(mode="after")
    def graph(self) -> "Workspace":
        ids = [r.id for r in self.requests]
        if len(set(ids)) != len(ids):
            raise ValueError("Two requests have the same id")
        needs = {r.id: r.needs for r in self.requests}
        for r in self.requests:
            for n in r.needs:
                if n not in needs:
                    raise ValueError(f"{r.id} needs {n}, which is not on the list")
        done: set[str] = set()

        def walk(node: str, path: tuple[str, ...]) -> None:
            if node in path:
                raise ValueError("These requests wait for each other: " + " → ".join((*path[path.index(node):], node)))
            if node not in done:
                for n in needs[node]:
                    walk(n, (*path, node))
                done.add(node)

        for i in ids:
            walk(i, ())
        return self
