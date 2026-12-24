"""Reads the output of `terraform show -json <planfile>`."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from functools import cached_property
from typing import Any

HANDLES = ("id", "arn", "name", "url", "key_id", "bucket", "public_ip")


class PlanError(ValueError):
    pass


@dataclass(frozen=True, eq=False)
class Change:
    address: str
    module: str
    type: str
    name: str
    index: str | int | None
    provider: str
    action: str
    before: dict
    after: dict
    unknown: dict
    hidden: frozenset[str]
    replace_paths: tuple[str, ...]
    previous_address: str | None

    def shown(self, attribute: str, value: Any) -> str:
        if attribute in self.hidden:
            return "(sensitive)"
        text = value if isinstance(value, str) else json.dumps(value)
        return text if len(text) <= 160 else text[:157] + "..."

    def shown_pair(self, attribute: str, before: Any, after: Any) -> tuple[str, str]:
        """Both sides of a difference. Long values start shortly before the first character that differs."""
        a, b = (v if isinstance(v, str) else json.dumps(v) for v in (before, after))
        if attribute in self.hidden or max(len(a), len(b)) <= 160:
            return self.shown(attribute, before), self.shown(attribute, after)
        start = max(0, next((i for i, (x, y) in enumerate(zip(a, b, strict=False)) if x != y), 0) - 30)
        head = "..." if start else ""
        return self.shown(attribute, head + a[start:]), self.shown(attribute, head + b[start:])

    @property
    def handles(self) -> set[str]:
        """The values other resources use to point at this one."""
        return {self.before[k] for k in HANDLES if isinstance(self.before.get(k), str) and self.before[k]}


@dataclass(frozen=True, eq=False)
class Plan:
    changes: tuple[Change, ...]
    variables: dict[str, Any]
    terraform_version: str
    errored: bool
    complete: bool
    outputs_change: bool
    configuration: dict = field(repr=False)

    def by_action(self, *actions: str) -> list[Change]:
        return [c for c in self.changes if c.action in actions]

    @cached_property
    def pending(self) -> bool:
        """Something is still to be applied, so units that read this one may be planned on old values."""
        return self.outputs_change or any(
            c.action not in ("no-op", "read") or c.previous_address for c in self.changes)

    @property
    def unfinished(self) -> str:
        if self.errored:
            return "Terraform marked this plan as failed."
        return "" if self.complete else "Terraform marked this plan as partial, for example after -target."

    @cached_property
    def by_address(self) -> dict[str, Change]:
        return {c.address: c for c in self.changes}

    @cached_property
    def _expressions(self) -> dict[tuple[str, str], dict]:
        out: dict[tuple[str, str], dict] = {}
        for module in {c.module for c in self.changes}:
            for resource in (self._module(module) or {}).get("resources", []):
                out[(module, resource.get("address"))] = resource.get("expressions", {})
        return out

    def attributes(self, change: Change) -> list[str]:
        return list(self._expressions.get((change.module, f"{change.type}.{change.name}"), {}))

    def references(self, change: Change, attribute: str) -> list[str]:
        """What the configuration refers to when it sets a top-level attribute. Nested blocks are not followed."""
        expression = self._expressions.get((change.module, f"{change.type}.{change.name}"), {}).get(attribute)
        return list(expression.get("references", [])) if isinstance(expression, dict) else []

    @cached_property
    def links(self) -> dict[tuple[str, str], str]:
        """(address, attribute) -> the one resource address it refers to, each.key and count.index filled in."""
        out = {}
        for change in self.changes:
            for attribute in self.attributes(change):
                if hit := self._referenced(change, attribute):
                    out[(change.address, attribute)] = hit
        return out

    @cached_property
    def linked_from(self) -> dict[str, list[tuple[Change, str]]]:
        out: dict[str, list[tuple[Change, str]]] = {}
        for (address, attribute), hit in self.links.items():
            out.setdefault(hit, []).append((self.by_address[address], attribute))
        return out

    def _referenced(self, change: Change, attribute: str) -> str | None:
        refs = self.references(change, attribute)
        index = f"[{json.dumps(change.index)}]" if "each.key" in refs or "count.index" in refs else ""
        names = [r for r in refs if r not in ("each.key", "count.index")]
        if any(r.startswith(("var.", "local.", "module.", "data.", "each.", "path.")) for r in names):
            return None
        prefix = f"{change.module}." if change.module else ""
        hits = {prefix + r + index for r in names} & self.by_address.keys()
        return hits.pop() if len(hits) == 1 else None

    def root_variable(self, change: Change, attribute: str) -> str | None:
        """The unit input that decides an attribute, followed up through the module calls."""
        refs = self.references(change, attribute)
        path = module_path(change.module)
        while True:
            names = {r.split(".")[1] for r in refs if r.startswith("var.")}
            if len(names) != 1 or any(not r.startswith("var.") for r in refs):
                return None
            name = names.pop()
            if not path:
                return name
            parent = self._module(path[:-1]) or {}
            call = parent.get("module_calls", {}).get(path[-1], {})
            expression = call.get("expressions", {}).get(name)
            if not isinstance(expression, dict):
                return None
            refs, path = list(expression.get("references", [])), path[:-1]

    def output_references(self, output: str) -> list[str]:
        out = self.configuration.get("root_module", {}).get("outputs", {}).get(output, {})
        return list(out.get("expression", {}).get("references", []))

    def _module(self, where: str | list[str]) -> dict | None:
        module = self.configuration.get("root_module", {})
        for name in module_path(where) if isinstance(where, str) else where:
            module = module.get("module_calls", {}).get(name, {}).get("module")
            if module is None:
                return None
        return module


def module_path(address: str) -> list[str]:
    return re.findall(r"(?:^|\.)module\.([\w-]+)", re.sub(r"\[[^\]]*\]", "", address or ""))


def _action(actions: list[str]) -> str:
    if sorted(actions) == ["create", "delete"]:
        return "replace"
    if len(actions) == 1 and actions[0] in ("create", "delete", "update", "no-op", "read", "forget"):
        return actions[0]
    raise PlanError(f"The plan holds an action this tool does not know: {actions!r}.")


def _hidden(change: dict) -> frozenset[str]:
    names: set[str] = set()
    for side in ("before_sensitive", "after_sensitive"):
        mask = change.get(side)
        if isinstance(mask, dict):
            names |= {k for k, v in mask.items() if _any_true(v)}
    return frozenset(names)


def _any_true(value: Any) -> bool:
    if isinstance(value, dict):
        return any(_any_true(v) for v in value.values())
    if isinstance(value, list):
        return any(_any_true(v) for v in value)
    return value is True


def _refuse(constant: str) -> None:
    raise ValueError(f"{constant} is not JSON")


def parse_plan(raw: Any) -> Plan:
    if isinstance(raw, str):
        try:
            text = raw
            raw = json.loads(raw, parse_constant=_refuse)
            if "\\ud" in text.lower():
                json.dumps(raw, ensure_ascii=False).encode()  # half of a character pair cannot be sent back
        except (ValueError, RecursionError) as error:
            raise PlanError(
                "This is not JSON. Save the plan with -out, then run `terragrunt show -json <planfile>`."
            ) from error
    if not isinstance(raw, dict) or "format_version" not in raw:
        raise PlanError("This is JSON, but not a Terraform plan. It needs the output of `terragrunt show -json`.")
    if not isinstance(raw.get("configuration"), dict) or not isinstance(raw["configuration"].get("root_module", {}), dict):
        raise PlanError("This is a state file or a partial plan. Run `show -json` on a saved plan file, not on state.")
    try:
        return Plan(
            changes=tuple(
                _change(c) for c in raw.get("resource_changes") or [] if c.get("mode", "managed") == "managed"
            ),
            variables={k: (v or {}).get("value") for k, v in (raw.get("variables") or {}).items()},
            terraform_version=str(raw.get("terraform_version", "")),
            errored=bool(raw.get("errored", False)),
            complete=raw.get("complete", True) is not False,
            outputs_change=any(o.get("actions") != ["no-op"] for o in (raw.get("output_changes") or {}).values()),
            configuration=raw["configuration"],
        )
    except (KeyError, TypeError, AttributeError) as error:
        raise PlanError(f"The plan is damaged: {type(error).__name__} at {error}.") from error


def _change(raw: dict) -> Change:
    change = raw["change"]
    unknown = change.get("after_unknown")
    return Change(
        address=raw["address"],
        module=raw.get("module_address") or "",
        type=raw["type"],
        name=raw["name"],
        index=raw.get("index"),
        provider=raw.get("provider_name", ""),
        action=_action(change["actions"]),
        before=dict(change.get("before") or {}),
        after=dict(change.get("after") or {}),
        unknown=unknown if isinstance(unknown, dict) else {},
        hidden=_hidden(change),
        replace_paths=tuple(dict.fromkeys(str(p[0]) for p in change.get("replace_paths") or [] if p)),
        previous_address=raw.get("previous_address"),
    )
