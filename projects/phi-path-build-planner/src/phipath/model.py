"""A solution design as text: what the parts are, and what travels between them."""
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

IDENTIFIERS = {"member_id", "patient_name", "date_of_birth", "phone", "email", "address", "record_number", "photo"}
CONTENT = {"question", "prompt", "completion", "message", "note_text", "summary", "transcript", "document", "embedding",
           "claim_lines", "diagnosis", "medication", "lab_result", "visit_reason", "image", "recording"}
SAFE = {"tokens", "cost", "latency", "model_name", "status", "client_id", "user_role", "site", "group_counts",
        "request_id", "time"}

MAX_TEXT = 60_000
Text = Field(min_length=1, max_length=80)


class DesignError(ValueError):
    pass


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Component(Strict):
    id: str = Field(pattern=r"^[A-Za-z][A-Za-z0-9_-]{0,39}$")
    name: str = Text
    kind: Literal["person", "employer", "app", "agent", "model", "gateway", "records", "index", "store", "log",
                  "service"]
    run_by: Literal["us", "supplier"]
    runs_in: list[str] = Field(min_length=1, max_length=8)
    # Left out means the unsafe answer, so a gap in the text can only add a finding.
    agreement: bool = False
    holds_patient_data: bool = False
    removes_identifiers: Literal["no", "claimed", "tested"] = "no"
    split_by_client: Literal["none", "by_request", "by_token"] = "none"
    shared: bool = Field(default=False, exclude=True, init=False)

    @field_validator("removes_identifiers", mode="before")
    @classmethod
    def yaml_no(cls, v):
        return "no" if v is False else v


class Flow(Strict):
    model_config = ConfigDict(extra="forbid", strict=True, populate_by_name=True)
    source: str = Field(alias="from")
    to: str
    fields: list[str] = Field(min_length=1, max_length=20)
    auth: Literal["person", "workload", "shared_key", "none"]
    approval: Literal["none", "person"] = "none"
    needs_identity: bool = False
    smallest_group: int = Field(default=1, ge=1, le=100_000)
    team_says: Literal["", "no patient data"] = ""


class Design(Strict):
    name: str = Text
    hours_returned_per_week: int = Field(ge=1, le=100_000)
    clients: int = Field(ge=1, le=100_000)
    data_stays_in: list[str] = Field(min_length=1, max_length=8)
    components: list[Component] = Field(min_length=1, max_length=30)
    flows: list[Flow] = Field(min_length=1, max_length=80)


class Loader(yaml.SafeLoader):
    """Refuses a key written twice, which YAML otherwise settles silently in favour of the last."""

    def construct_mapping(self, node, deep=False):
        seen = set()
        for k, _ in node.value:
            key = self.construct_object(k, deep=True)
            if not isinstance(key, str):
                raise DesignError(f"Line {k.start_mark.line + 1}: a field name must be plain text.")
            if key in seen:
                raise DesignError(f"Line {k.start_mark.line + 1}: '{key}' is written twice.")
            seen.add(key)
        return super().construct_mapping(node, deep)


def _where(loc) -> str:
    out = []
    for part in loc:
        if isinstance(part, int):
            out[-1] = f"{out[-1]} {part + 1}"
        else:
            out.append(str(part))
    return ", ".join(out)


def parse_design(text: str) -> Design:
    if len(text) > MAX_TEXT:
        raise DesignError(f"The design is longer than {MAX_TEXT} characters.")
    try:
        if any(isinstance(t, yaml.AnchorToken | yaml.AliasToken) for t in yaml.scan(text)):
            raise DesignError("Write every part out in full: anchors and aliases are not read.")
        data = yaml.load(text, Loader)
    except yaml.YAMLError as e:
        mark = getattr(e, "problem_mark", None)
        raise DesignError(f"Not readable as YAML{f' near line {mark.line + 1}' if mark else ''}. "
                          "Look for a missing bracket, comma, colon or quote, or a wrong indent.") from None
    except RecursionError:
        raise DesignError("Not readable as YAML: nested too deeply.") from None
    except ValueError as e:
        raise e if isinstance(e, DesignError) else DesignError(f"Not readable as YAML: {e}.") from None
    if not isinstance(data, dict):
        raise DesignError("This is not a design. It needs name, clients, data_stays_in, components and flows.")
    try:
        d = Design.model_validate(data)
    except ValidationError as e:
        first = min(e.errors(), key=lambda x: x["type"] != "extra_forbidden")  # a misspelt name explains a missing one
        more = f" ({e.error_count() - 1} more after this one)" if e.error_count() > 1 else ""
        what = {"missing": "is missing", "extra_forbidden": "is not a field this check knows"}.get(
            first["type"], first["msg"][0].lower() + first["msg"][1:])
        raise DesignError(f"{_where(first['loc'])}: {what}.{more}") from None
    ids = [c.id for c in d.components]
    for i in ids:
        if ids.count(i) > 1:
            raise DesignError(f"components: the id '{i}' is used twice.")
        if i.startswith("shared_"):
            raise DesignError(f"components: the id '{i}' starts with shared_, which is kept for the shared safeguards.")
    for n, f in enumerate(d.flows, 1):
        for end in (f.source, f.to):
            if end not in ids:
                raise DesignError(f"flows {n}: there is no component '{end}'.")
        if f.source == f.to:
            raise DesignError(f"flows {n}: '{f.to}' sends to itself.")
    return d
