"""The made-up hospital, read from YAML. The classes are the schema: an unknown key is an error."""
from functools import lru_cache
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator

DATA = Path(__file__).parent / "data"


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Capability(Strict):
    name: str
    owner: str | None = None


class Rule(Strict):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)
    id: str
    with_: str = Field(alias="with")
    and_: str = Field("patient_files", alias="and")
    approver: str
    text: str


class Role(Strict):
    name: str
    perms: dict[str, bool] = {}
    lockdown: bool = False
    blocks: list[str] = []

    @field_validator("perms", mode="before")
    @classmethod
    def default_is_not_set(cls, perms):
        """A permission written as "default" says nothing: the same as leaving it out."""
        return {k: v for k, v in perms.items() if v != "default"}


class Team(Strict):
    name: str
    person: str
    size: int
    shared_role: str


class Group(Strict):
    name: str
    roles: list[str]
    members: set[str]
    synced: bool = False


class Person(Strict):
    team: str
    number: int
    direct_roles: list[str] = []


class World(Strict):
    capabilities: dict[str, Capability]
    workspace: dict[str, bool]
    rules: list[Rule]
    approvers: dict[str, str]
    roles: dict[str, Role]
    teams: dict[str, Team]
    groups: dict[str, Group]
    people: dict[str, Person]

    def copy_(self) -> "World":
        return self.model_copy(deep=True)

    def members(self, team: str) -> list[str]:
        return [pid for pid, p in self.people.items() if p.team == team]

    def label(self, pid: str) -> str:
        p = self.people[pid]
        return f"{self.teams[p.team].person} {p.number}"


class Request(Strict):
    id: str
    team: str
    text: str
    owner_yes: list[str] = []


class Case(Strict):
    id: int
    team: str
    setting: str
    given: str
    expect: str
    owner_yes: bool = False
    mentions_patients: bool = False
    then: list[str] = []
    text: str = ""


def _read(name: str):
    return yaml.safe_load((DATA / name).read_text())


def _numbers(spec) -> list[int]:
    if isinstance(spec, str):
        first, last = spec.split("-")
        return list(range(int(first), int(last) + 1))
    return spec


@lru_cache
def _base() -> World:
    raw = _read("workspace.yaml")
    teams = {key: Team(**t) for key, t in raw["teams"].items()}
    people = {f"{key}:{n}": Person(team=key, number=n) for key, t in teams.items() for n in range(1, t.size + 1)}
    for d in raw["direct_roles"]:
        people[f"{d['team']}:{d['person']}"].direct_roles.append(d["role"])
    groups = {
        key: Group(name=teams[key].name, roles=roles, synced=True, members={p for p in people if people[p].team == key})
        for key, roles in raw["team_group_roles"].items()
    }
    for key, g in raw["groups"].items():
        members = {f"{team}:{n}" for team, spec in g["members"].items() for n in _numbers(spec)}
        groups[key] = Group(name=g["name"], roles=g["roles"], members=members)
    world = World(
        capabilities=raw["capabilities"], workspace=raw["workspace_default"], rules=raw["rules"],
        approvers=raw["approvers"], roles=raw["roles"], teams=teams, groups=groups, people=people,
    )
    missing = {m for g in groups.values() for m in g.members} - set(people)
    if missing:
        raise ValueError(f"group members who do not exist: {sorted(missing)}")
    return world


def load_world() -> World:
    return _base().copy_()


def load_requests() -> list[Request]:
    return [Request(**r) for r in _read("requests.yaml")]


def load_cases() -> list[Case]:
    return [Case(**c) for c in _read("cases.yaml")]
