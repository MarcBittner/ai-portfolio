"""estate.yaml: the team, its hours, and what the pipeline files cannot say."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from . import yamlpos
from .errors import ReadError

Hours = Annotated[float, Field(ge=0, le=200, allow_inf_nan=False)]
Name = Annotated[str, Field(min_length=1, max_length=80)]
System = Literal["github", "azure", "jenkins", "gitlab"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Person(_Strict):
    who: Name
    knows: list[System] = Field(max_length=4)
    hours: Hours


class Costs(_Strict):
    edit: Hours = 1
    setting: Hours = 0.5
    by_hand: Hours = 3
    missing: Hours = 6


class PipelineFacts(_Strict):
    team: Annotated[str, Field(max_length=80)] = "not listed"
    releases_a_week: int = Field(1, ge=0, le=10_000)
    protected: list[Name] = Field([], max_length=20)
    production: list[Name] = Field([], max_length=20)
    path: Annotated[str, Field(max_length=200, pattern=r"^[\w./ -]+$")] = "pipeline.yml"

    def known(self, commands: dict) -> dict:
        return {"protected": self.protected, "production": self.production, "commands": commands}


class Commands(_Strict):
    tests: list[Name] = Field([], max_length=20)
    code: list[Name] = Field([], max_length=20)
    vulnerability: list[Name] = Field([], max_length=20)
    approval: list[Name] = Field([], max_length=20)


class Estate(_Strict):
    team: list[Person] = Field([], max_length=12)
    hours: Costs = Costs()
    pipelines: dict[str, PipelineFacts] = {}
    commands: Commands = Commands()

    def facts(self, name: str) -> PipelineFacts:
        return self.pipelines.get(name) or PipelineFacts()

    def known(self, name: str) -> dict:
        return self.facts(name).known(self.commands.model_dump())


def read_estate(text: str) -> Estate:
    try:
        found = Estate.model_validate(yamlpos.load(text))
    except ValidationError as error:
        problem = error.errors()[0]
        where = ".".join(str(p) for p in problem["loc"])
        raise ReadError(f"{where}: {problem['msg'].removeprefix('Value error, ')}") from error
    except RecursionError:
        raise ReadError("The file is nested too deeply.") from None
    names = [p.who for p in found.team]
    if len(set(names)) != len(names):
        raise ReadError("team: two people have the same name")
    return found


def with_reviewer(text: str, pipeline: str, environment: str) -> str:
    """The same estate.yaml, with one more environment that has a required approver."""
    doc = yamlpos.load(text)
    pipelines = doc.get("pipelines")
    facts = pipelines.get(pipeline) if isinstance(pipelines, dict) else None
    if not isinstance(facts, yamlpos.Map):
        raise ReadError(f"estate.yaml has no entry with keys for {pipeline}. Add one under `pipelines`.")
    lines = text.split("\n")
    if "protected" in facts:
        at = facts.at("protected") - 1
        if "]" not in lines[at]:
            raise ReadError(f"Add `{environment}` to `protected` of {pipeline} by hand.", at + 1)
        head, _, tail = lines[at].partition("]")
        lines[at] = f"{head}{'' if head.rstrip().endswith('[') else ', '}{environment}]{tail}"
    else:
        first = lines[facts.line - 1]
        indent = first[: len(first) - len(first.lstrip())]
        lines.insert(facts.line - 1, f"{indent}protected: [{environment}]")
    new = "\n".join(lines)
    if environment not in read_estate(new).facts(pipeline).protected:
        raise ReadError(f"Add `{environment}` to `protected` of {pipeline} by hand.")
    return new
