"""Layered integration configuration: platform, export system, source, client. Lower layers win."""

import re
from functools import lru_cache
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

LAYERS = ("platform", "family", "source", "client")
TIERS = ("employee_only", "employee_spouse", "employee_partner", "employee_children", "family")
FIELDS = ("member_id", "plan", "tier", "effective_date", "end_date", "premium")
FieldName = Literal["member_id", "plan", "tier", "effective_date", "end_date", "premium"]
Tier = Literal["employee_only", "employee_spouse", "employee_partner", "employee_children", "family"]


class ConfigError(ValueError):
    pass


class Checks(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    trailer_count: bool | None = None
    max_missing_share: float | None = Field(None, ge=0, le=1)
    max_moved_share: float | None = Field(None, ge=0, le=1)


class Patch(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    format: Literal["csv", "fixed"] | None = None
    delimiter: Literal[",", "|", ";", "\t"] | None = None
    mode: Literal["full", "changes"] | None = None
    date_format: str | list[str] | None = None
    columns: dict[FieldName, str | list[str]] | None = None
    positions: dict[FieldName, list[int]] | None = None
    tiers: dict[str, Tier] | None = None
    checks: Checks | None = None

    @field_validator("date_format")
    @classmethod
    def known_tokens(cls, value):
        for fmt in [value] if isinstance(value, str) else value or []:
            date_pattern(fmt)
        if value is not None and not value:
            raise ValueError("name at least one date format")
        if isinstance(value, list) and len(value) > 5:
            raise ValueError("name at most five date formats")
        return value

    @field_validator("columns")
    @classmethod
    def headers_named(cls, value):
        if value and any(not v for v in value.values()):
            raise ValueError("name at least one header for each column")
        if value and any(isinstance(v, list) and len(v) > 5 for v in value.values()):
            raise ValueError("name at most five headers for each column")
        return value

    @field_validator("positions")
    @classmethod
    def spans(cls, value):
        for name, span in (value or {}).items():
            if len(span) != 2 or not 0 <= span[0] < span[1] <= 500:
                raise ValueError(f"{name} needs [start, end]")
        return value


@lru_cache(maxsize=256)
def date_pattern(fmt: str) -> re.Pattern:
    if sorted(re.findall(r"YYYY|MM|DD", fmt)) != ["DD", "MM", "YYYY"] or re.sub(r"YYYY|MM|DD|[-/. ]", "", fmt):
        raise ValueError(f'"{fmt[:30]}" is not a date format. Use YYYY, MM and DD once each, such as DD/MM/YYYY')
    out = re.escape(fmt).replace("YYYY", r"(?P<y>\d{4})").replace("MM", r"(?P<m>\d{2})").replace("DD", r"(?P<d>\d{2})")
    return re.compile(out)


class _Loader(yaml.SafeLoader):
    """No aliases (they expand without limit) and no repeated keys (YAML would keep the last one silently)."""

    def compose_node(self, parent, index):
        if self.check_event(yaml.events.AliasEvent):
            raise ConfigError("YAML aliases are not accepted here")
        return super().compose_node(parent, index)

    def construct_mapping(self, node, deep=False):
        keys = [self.construct_object(k, deep=True) for k, _ in node.value]
        for key in keys:
            if keys.count(key) > 1:
                raise ConfigError(f'"{key}" appears twice in the same block')
        return super().construct_mapping(node, deep)


# YAML 1.1 reads NO, ON and Y as booleans. Those are ordinary codes in an enrollment file.
_Loader.yaml_implicit_resolvers = {
    k: [(tag, rx) for tag, rx in v if tag not in ("tag:yaml.org,2002:bool", "tag:yaml.org,2002:timestamp")]
    for k, v in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
for first in "tTfF":
    _Loader.yaml_implicit_resolvers.setdefault(first, []).insert(
        0, ("tag:yaml.org,2002:bool", re.compile(r"^(?:true|True|TRUE|false|False|FALSE)$"))
    )


def parse_patch(text: str) -> dict:
    if len(text) > 4000:
        raise ConfigError("The edit is longer than 4,000 characters")
    try:
        raw = yaml.load(text, _Loader)
    except ConfigError:
        raise
    except RecursionError:
        raise ConfigError("The edit is nested too deeply") from None
    except (yaml.YAMLError, ValueError) as e:
        mark = getattr(e, "problem_mark", None)
        where = f" at line {mark.line + 1}" if mark else ""
        raise ConfigError(f"This is not valid YAML{where}: {getattr(e, 'problem', None) or 'cannot be read'}") from None
    if raw is None:
        raise ConfigError("The edit is empty. Write at least one setting")
    if not isinstance(raw, dict):
        raise ConfigError("The edit must be settings, such as date_format: DD/MM/YYYY")
    patch = clean(raw)
    if not patch:
        raise ConfigError("The edit is empty. Write at least one setting")
    return patch


def clean(raw: dict) -> dict:
    try:
        return Patch.model_validate(raw).model_dump(exclude_none=True)
    except ValidationError as e:
        first = e.errors()[0]
        where = ".".join(str(x) for x in first["loc"] if not str(x).startswith(("list[", "str")))
        if first["type"] == "extra_forbidden":
            raise ConfigError(f'"{where}" is not a setting this platform knows') from None
        if first["loc"][-1] == "[key]":
            raise ConfigError(f"{first['loc'][0]}: put quotes around {first['loc'][1]}, codes are text") from None
        message = first["msg"].removeprefix("Value error, ")
        raise ConfigError(f"{where}: {message}") from None


def merge(*layers: dict) -> dict:
    """Maps merge key by key, everything else replaces. The later layer wins."""
    out: dict = {}
    for layer in layers:
        for key, value in layer.items():
            if isinstance(value, dict) and isinstance(out.get(key), dict):
                out[key] = {**out[key], **value}
            else:
                out[key] = dict(value) if isinstance(value, dict) else value
    return out


def leaves(patch: dict) -> list[tuple[str, ...]]:
    return [(k, s) for k, v in patch.items() if isinstance(v, dict) for s in v] + [
        (k,) for k, v in patch.items() if not isinstance(v, dict)
    ]


def lookup(cfg: dict, path: tuple[str, ...]):
    for part in path:
        cfg = cfg.get(part) if isinstance(cfg, dict) else None
    return cfg


def only(cfg: dict, paths: list[tuple[str, ...]]) -> dict:
    """The current value of each path, written as a patch. Used to pin a client to what works today."""
    out: dict = {}
    for path in paths:
        value = lookup(cfg, path)
        if value is None:
            continue
        if len(path) == 2:
            out.setdefault(path[0], {})[path[1]] = value
        else:
            out[path[0]] = value
    return out


def weakened(old: dict, new: dict) -> list[str]:
    """Safety checks that the new configuration loosens."""
    a, b = old["checks"], new["checks"]
    out = ["trailer_count"] if a["trailer_count"] and not b["trailer_count"] else []
    if old["mode"] == "full" and new["mode"] == "changes":
        out.append("mode: changes switches off the check for missing people")
    return out + [k for k in ("max_missing_share", "max_moved_share") if b[k] > a[k]]


def to_yaml(patch: dict) -> str:
    parts = [yaml.safe_dump({k: v}, sort_keys=False, default_flow_style=None, width=200).strip() for k, v in patch.items()]
    return "".join((p[1:-1] if p.startswith("{") else p) + "\n" for p in parts)
