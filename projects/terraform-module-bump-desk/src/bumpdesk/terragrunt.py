"""Reads terragrunt.hcl files: who depends on whom, which inputs come from where, and which values are mocks."""

from __future__ import annotations

import posixpath
import re
from dataclasses import dataclass, field
from typing import Any

import hcl2

WIRE = re.compile(r"dependency\.([\w-]+)\.outputs\.([\w-]+)((?:\[[^\]]+\]|\.[\w-]+)*)")
STEP = re.compile(r"""\[\s*\\?"?([^"\]\\]+)\\?"?\s*\]|\.([\w-]+)""")


class HclError(ValueError):
    pass


@dataclass(frozen=True)
class Wire:
    """An input that is exactly one output of another unit."""

    unit: str
    output: str
    path: tuple[str, ...]
    mock: Any

    @property
    def label(self) -> str:
        return self.output + "".join(f'["{p}"]' for p in self.path)


@dataclass
class UnitFile:
    depends_on: list[str] = field(default_factory=list)
    wires: dict[str, Wire] = field(default_factory=dict)


def parse_unit(path: str, text: str) -> UnitFile:
    try:
        raw = hcl2.loads(text if text.endswith("\n") else text + "\n")
    except Exception as error:  # the parser raises many unrelated types
        raise HclError(f"{path}/terragrunt.hcl could not be read as HCL.") from error
    units, mocks = {}, {}
    for block in raw.get("dependency", []):
        for name, body in block.items():
            units[name] = _resolve(path, body.get("config_path", ""))
            mocks[name] = body.get("mock_outputs") or {}
    out = UnitFile(depends_on=[u for u in units.values() if u])
    for block in raw.get("dependencies", []):
        out.depends_on += [u for p in block.get("paths", []) if (u := _resolve(path, p))]
    out.depends_on = sorted(set(out.depends_on))
    inputs = raw.get("inputs") or {}
    for name, value in inputs.items() if isinstance(inputs, dict) else ():
        found = WIRE.fullmatch(value.removeprefix("${").removesuffix("}")) if isinstance(value, str) else None
        if found and units.get(found[1]):
            steps = tuple(a or b for a, b in STEP.findall(found[3]))
            out.wires[name] = Wire(units[found[1]], found[2], steps, _dig(mocks[found[1]].get(found[2]), steps))
    return out


def _resolve(path: str, config_path: str) -> str | None:
    if not isinstance(config_path, str) or "${" in config_path:
        return None
    return posixpath.normpath(posixpath.join(path, config_path))


def _dig(value: Any, steps: tuple[str, ...]) -> Any:
    for step in steps:
        if isinstance(value, dict):
            value = value.get(step)
        elif isinstance(value, list) and step.isdigit() and int(step) < len(value):
            value = value[int(step)]
        else:
            return None
    return value
