"""What a pilot is made of: teams, documents, agreed questions and the settings of the retrieval pipeline."""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

EVERYONE = "everyone"

KNOBS = {
    "pieces": ["fixed", "overlap", "sections"],
    "search": ["vector", "keyword", "both"],
    "glossary": ["off", "on"],
    "rerank": ["off", "on"],
    "permission": ["off", "after", "before"],
    "versions": ["all", "current"],
    "passages": [3, 5, 8],
    "refuse": ["off", "lenient", "strict"],
}

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Line = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Ident = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9-]{0,39}$")]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Settings(Strict):
    """The defaults are the usual first pilot: fixed pieces, vector search, nothing filtered."""

    pieces: Literal["fixed", "overlap", "sections"] = "fixed"
    search: Literal["vector", "keyword", "both"] = "vector"
    glossary: Literal["off", "on"] = "off"
    rerank: Literal["off", "on"] = "off"
    permission: Literal["off", "after", "before"] = "off"
    versions: Literal["all", "current"] = "all"
    passages: Literal[3, 5, 8] = 3
    refuse: Literal["off", "lenient", "strict"] = "off"


class Team(Strict):
    name: Name
    people: int = Field(ge=0, le=1_000_000)


class Document(Strict):
    id: Ident
    title: Name
    readers: list[Name] = Field(default_factory=list, max_length=9)
    replaced_by: str | None = None
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=8000)]

    def open_to(self, team: str) -> bool:
        """No readers named means nobody: a missing label must not open a document."""
        return EVERYONE in self.readers or team in self.readers


class Question(Strict):
    id: Ident
    text: Line
    team: Name
    expect: Literal["answer", "decline"] = "answer"
    document: str | None = None
    facts: list[Name] = Field(default_factory=list, max_length=6)
    held_back: bool = False


class Term(Strict):
    says: Name
    means: Name


class Workspace(Strict):
    name: Line = "Document assistant"
    teams: list[Team] = Field(min_length=1, max_length=8)
    documents: list[Document] = Field(min_length=1, max_length=40)
    questions: list[Question] = Field(min_length=1, max_length=40)
    glossary: list[Term] = Field(default_factory=list, max_length=40)
    pilot: Settings = Settings()
    effort: dict[str, dict[str, Annotated[float, Field(ge=0, le=60)]]]
    days_left: float = Field(ge=0, le=250)
    questions_per_month: int = Field(ge=0, le=100_000_000)
    price_per_million: float = Field(ge=0, le=1000)
    filter_rule: Literal["prompt", "search"] = "prompt"
    cost_ceiling: float = Field(ge=0, le=10_000_000)

    @model_validator(mode="after")
    def references_hold(self):
        teams = [t.name for t in self.teams]
        docs = {d.id for d in self.documents}
        asked = [q.id for q in self.questions]
        for label, names in (("team", teams), ("document", [d.id for d in self.documents]), ("question", asked)):
            twice = {n for n in names if names.count(n) > 1}
            if twice:
                raise ValueError(f"Two entries share the {label} name {min(twice)}")
        if any(t.lower() == EVERYONE for t in teams):
            raise ValueError("A team cannot be called Everyone: that name opens a document to all teams")
        for d in self.documents:
            unknown = [r for r in d.readers if r not in teams and r != EVERYONE]
            if unknown:
                raise ValueError(f"{d.title}: no team is called {unknown[0]}")
            if d.replaced_by is not None and (d.replaced_by not in docs or d.replaced_by == d.id):
                raise ValueError(f"{d.title}: the document that replaces it is not in the list")
        for q in self.questions:
            if q.team not in teams:
                raise ValueError(f"Question {q.id}: no team is called {q.team}")
            if q.expect == "answer" and (q.document not in docs or not q.facts):
                raise ValueError(f"Question {q.id} needs a source document and at least one agreed fact")
        if sum(len(d.text) for d in self.documents) > 80_000:
            raise ValueError("All documents together may hold at most 80,000 characters")
        for knob, options in KNOBS.items():
            missing = [o for o in options if str(o) not in self.effort.get(knob, {})]
            if missing:
                raise ValueError(f"No effort in days for {knob} = {missing[0]}")
        return self
