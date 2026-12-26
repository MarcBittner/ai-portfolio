"""The check as a closed set of settings. Nothing else in the YAML is accepted."""
import math
from typing import Annotated, Any, Literal

import yaml
from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, ValidationError

from .feeds import SAFE_NAME, InputError

CLASS_PATH = "tolerance_bps.by_asset_class."


def _number(v: Any) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not 0 < v <= 10_000:
        raise ValueError("must be a number of basis points above 0 and up to 10000")
    return round(float(v), 4)


def _days(v: Any) -> int:
    if isinstance(v, bool) or not isinstance(v, int) or not 0 <= v <= 5:
        raise ValueError("must be a whole number from 0 (off) to 5")
    return v


def _class_name(v: Any) -> str:
    if not isinstance(v, str) or not SAFE_NAME.fullmatch(v):
        raise ValueError("is not a usable asset class name")
    return v


Bps = Annotated[float, BeforeValidator(_number)]


class Tolerance(BaseModel):
    model_config = ConfigDict(extra="forbid")
    default: Bps
    by_asset_class: dict[Annotated[str, BeforeValidator(_class_name)], Bps] = Field(default_factory=dict)


class Config(BaseModel):
    model_config = ConfigDict(extra="forbid")
    check: Literal["nav_move_vs_benchmark"] = "nav_move_vs_benchmark"
    tolerance_bps: Tolerance
    distributions: Literal["ignore", "add_back"] = "ignore"
    when_input_missing: Literal["pass", "not_tested"] = "pass"
    unchanged_nav_days: Annotated[int, BeforeValidator(_days)] = 0

    def tolerance_for(self, asset_class: str) -> float:
        return self.tolerance_bps.by_asset_class.get(asset_class, self.tolerance_bps.default)

    def with_value(self, path: str, value) -> "Config":
        """A copy with one setting changed. None takes a class tolerance out again."""
        data = self.model_dump()
        if path.startswith(CLASS_PATH):
            name = path.removeprefix(CLASS_PATH)
            data["tolerance_bps"]["by_asset_class"].pop(name, None)
            if value is not None:
                data["tolerance_bps"]["by_asset_class"][name] = value
        elif path == "tolerance_bps.default":
            data["tolerance_bps"]["default"] = value
        else:
            data[path] = value
        return Config.model_validate(data)


def tidy(n: float) -> str:
    return f"{n:.4f}".rstrip("0").rstrip(".")


class _Loader(yaml.SafeLoader):
    def compose_node(self, parent, index):
        event = self.peek_event()
        if isinstance(event, yaml.AliasEvent) or getattr(event, "anchor", None):
            raise InputError(f"Line {event.start_mark.line + 1}: YAML anchors are not used here.")
        return super().compose_node(parent, index)


def _mapping(loader: _Loader, node: yaml.MappingNode) -> dict:
    out = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=True)
        if not isinstance(key, str):
            raise InputError(f"Line {key_node.start_mark.line + 1}: a setting name must be text.")
        if key in out:
            raise InputError(f"Line {key_node.start_mark.line + 1}: '{key[:60]}' is there twice.")
        out[key] = loader.construct_object(value_node, deep=True)
    return out


_Loader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _mapping)


def parse_yaml(text: str) -> Config:
    if len(text) > 10_000:
        raise InputError("The check is longer than 10,000 characters.")
    try:
        data = yaml.load(text, Loader=_Loader)
    except yaml.YAMLError as e:
        mark = getattr(e, "problem_mark", None)
        line = f"line {mark.line + 1}: " if mark else ""
        raise InputError(f"This is not valid YAML. {line}{getattr(e, 'problem', None) or 'cannot be read'}.") from None
    except (ValueError, RecursionError) as e:
        raise e if isinstance(e, InputError) else InputError("This is not valid YAML.") from None
    if data is None:
        raise InputError("The check is empty.")
    if not isinstance(data, dict):
        raise InputError("The check must be a list of 'name: value' settings.")
    try:
        return Config.model_validate(data)
    except ValidationError as e:
        first = e.errors()[0]
        path = ".".join(str(p) for p in first["loc"] if p != "[key]")[:120]
        why = {"extra_forbidden": "is not a setting of this check", "missing": "is missing"}.get(
            first["type"], first["msg"].removeprefix("Value error, "))
        raise InputError(f"{path}: {why}.") from None


def to_yaml(c: Config) -> str:
    lines = [f"check: {c.check}", "tolerance_bps:", f"  default: {tidy(c.tolerance_bps.default)}"]
    if c.tolerance_bps.by_asset_class:
        lines.append("  by_asset_class:")
        # json-style quotes keep names such as "Yes" or "401(k): bond" as text
        lines += [f'    "{name}": {tidy(v)}' for name, v in sorted(c.tolerance_bps.by_asset_class.items())]
    lines += [f"distributions: {c.distributions}", f"when_input_missing: {c.when_input_missing}",
              f"unchanged_nav_days: {c.unchanged_nav_days}"]
    return "\n".join(lines) + "\n"
