"""The five files of a replication change: the release, the task's JSON and the SQL for the reporting side."""

import json
import re
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .sqlguard import Refused

Text = Annotated[str, Field(max_length=40_000)]
Policy = Literal["LOG_ERROR", "SUSPEND_TABLE"]


class Plan(BaseModel):
    """What the visitor works on. `mode` says if the release is still to come or already went in."""

    mode: Literal["before", "after"] = "before"
    release: Text
    mappings: Text
    settings: Text
    endpoint: Text
    source_fix: Text = ""
    before_sql: Text = ""
    after_sql: Text = ""
    reload: list[Annotated[str, Field(pattern=r"^[A-Za-z_][A-Za-z0-9_]{0,62}$")]] = Field(default=[], max_length=10)


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)


class Locator(Strict):
    schema_name: str = Field(alias="schema-name")
    table_name: str = Field(alias="table-name")
    column_name: str | None = Field(default=None, alias="column-name")


class Rule(Strict):
    type: Literal["selection", "transformation"] = Field(alias="rule-type")
    id: str = Field(alias="rule-id")
    name: str = Field(alias="rule-name")
    at: Locator = Field(alias="object-locator")
    action: Literal["include", "exclude", "explicit", "remove-column"] = Field(alias="rule-action")
    target: Literal["column"] | None = Field(default=None, alias="rule-target")


class Mappings(Strict):
    rules: list[Rule] = Field(max_length=60)

    def _hits(self, rule: Rule, table: str) -> bool:
        return _like(rule.at.schema_name, "public") and _like(rule.at.table_name, table)

    def selects(self, table: str) -> bool:
        hits = [r.action for r in self.rules if r.type == "selection" and self._hits(r, table)]
        return bool(hits) and "exclude" not in hits

    def keeps(self, table: str, column: str) -> bool:
        return not any(
            r.action == "remove-column" and self._hits(r, table) and _like(r.at.column_name or "", column) for r in self.rules
        )


class Metadata(BaseModel):
    SupportLobs: bool = True
    FullLobMode: bool = False
    LimitedSizeLobMode: bool = True
    LobMaxSize: int = Field(default=32, ge=1, le=102400)


class Ddl(BaseModel):
    HandleSourceTableDropped: bool = True
    HandleSourceTableTruncated: bool = True
    HandleSourceTableAltered: bool = True


class Errors(BaseModel):
    DataErrorPolicy: Policy = "LOG_ERROR"
    TableErrorPolicy: Literal["SUSPEND_TABLE"] = "SUSPEND_TABLE"


class Validation(BaseModel):
    EnableValidation: bool = False


class Settings(BaseModel):
    TargetMetadata: Metadata = Metadata()
    ChangeProcessingDdlHandlingPolicy: Ddl = Ddl()
    ErrorBehavior: Errors = Errors()
    ValidationSettings: Validation = Validation()


def untested(text: str) -> list[str]:
    """The task settings in the file that the rehearsal reads past, so that the page can name them."""
    out = []
    for group, values in json.loads(text).items():
        if group not in Settings.model_fields:
            out.append(group)
        elif isinstance(values, dict):
            known = Settings.model_fields[group].annotation.model_fields
            out += [f"{group}.{k}" for k, v in values.items() if k not in known or (k == "EnableValidation" and v)]
    return out[:40]


class Endpoint(Strict):
    PluginName: Literal["test-decoding"] = "test-decoding"
    CaptureDdls: bool = True
    MapBooleanAsBoolean: bool = False


def _like(pattern: str, value: str) -> bool:
    """% is any text, _ is any one character and [_] is an underscore, as in DMS table mappings."""
    out = ""
    for part in re.findall(r"\[_\]|.", pattern, re.S):
        out += {"%": ".*", "_": ".", "[_]": "_"}.get(part, re.escape(part))
    return re.fullmatch(out, value, re.S) is not None


def read(model: type[BaseModel], text: str, file: str):
    try:
        data = json.loads(text)
    except (json.JSONDecodeError, RecursionError) as e:
        line = getattr(e, "lineno", 1)
        raise Refused(f"{file}, line {line}: this is not valid JSON.") from None
    try:
        return model.model_validate(data)
    except ValidationError as e:
        first = e.errors()[0]
        place = ".".join(str(p) for p in first["loc"]) or "the top level"
        raise Refused(f"{file}, {place}: {first['msg']}. The rehearsal does not model this setting.") from None
