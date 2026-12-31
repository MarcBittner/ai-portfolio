"""Reads Terraform text into resources, each with the region it lives in and its line numbers."""

import re
from dataclasses import dataclass, field
from typing import Any

import hcl2
from lark.exceptions import UnexpectedInput, VisitError

from .errors import ReadError

FILE = "main.tf"
REFERENCE = re.compile(r"^\$\{(aws_\w+)\.([\w-]+)(?:\[[^\]]*\])?\.(\w+)\}$")
# Locals can refer to locals, so without a limit a few lines unfold into gigabytes.
MOST_PARTS, LONGEST_VALUE = 20, 2000
SIMPLE = re.compile(r"\$\{(local|var)\.([\w-]+)\}")


@dataclass
class Resource:
    type: str
    name: str
    body: dict[str, Any]
    line: int
    end: int
    region: str | None
    sure: bool = True  # False when a count or for_each decides whether it exists, and that cannot be read

    @property
    def address(self) -> str:
        return f"{self.type}.{self.name}"


@dataclass
class Estate:
    text: str
    resources: list[Resource] = field(default_factory=list)
    providers: dict[str, str | None] = field(default_factory=dict)
    default_tags: dict[str, dict] = field(default_factory=dict)
    backend: dict | None = None
    has_other_backend: bool = False
    notes: list[str] = field(default_factory=list)
    values: dict[tuple[str, str], Any] = field(default_factory=dict)
    addresses: set[str] = field(default_factory=set)

    def of(self, kind: str) -> list[Resource]:
        return [r for r in self.resources if r.type == kind]

    def resolve(self, value: Any, depth: int = 0) -> Any:
        """Puts simple locals and variable defaults in place. Anything else stays an expression."""
        if not isinstance(value, str) or depth > 5:
            return value
        whole = SIMPLE.fullmatch(value)
        if whole:
            key = whole.groups()
            return self.resolve(self.values[key], depth + 1) if key in self.values else value

        if len(SIMPLE.findall(value)) > MOST_PARTS:
            return value

        def put(match: re.Match) -> str:
            found = self.values.get(match.groups())
            short = isinstance(found, int) or (isinstance(found, str) and len(found) <= LONGEST_VALUE)
            return str(found) if short else match.group(0)

        replaced = SIMPLE.sub(put, value)
        return self.resolve(replaced, depth + 1) if value != replaced and len(replaced) <= LONGEST_VALUE else value

    def literal(self, value: Any) -> Any:
        """The value, or None when it is an expression this reader cannot work out."""
        value = self.resolve(value)
        return None if isinstance(value, str) and "${" in value else value

    def target(self, value: Any) -> Resource | None:
        """The managed resource an expression such as aws_kms_key.data.arn points at."""
        match = REFERENCE.match(str(self.resolve(value)))
        if not match:
            return None
        address = f"{match.group(1)}.{match.group(2)}"
        return next((r for r in self.resources if r.address == address), None)

    def region_of(self, value: Any) -> str | None:
        """The region of the thing a reference or an ARN names. None when it cannot be told."""
        found = self.target(value)
        if found:
            return found.region
        text = self.literal(value)
        if isinstance(text, str) and text.startswith("arn:"):
            parts = text.split(":")
            return parts[3] or None if len(parts) > 5 else None
        return None

    def points_at(self, value: Any, resource: Resource, name: str) -> bool | None:
        """True, False, or None when the expression cannot be read."""
        found = self.target(value)
        if found:
            return found is resource
        text = self.literal(value)
        if text is None:
            return None
        return text == name or bool(re.search(rf"[:/]{re.escape(name)}$", str(text)))


def blocks(body: dict | None, *path: str) -> list[dict]:
    """The nested blocks at a path. HCL lets any block repeat, so this is always a list."""
    found = [body or {}]
    for step in path:
        following: list[dict] = []
        for item in found:
            value = item.get(step)
            if isinstance(value, list):
                following += [v for v in value if isinstance(v, dict)]
        found = following
    return found


def first(body: dict | None, *path: str) -> dict:
    return next(iter(blocks(body, *path)), {})


def _parse(text: str) -> dict:
    try:
        return hcl2.loads(text if text.endswith("\n") else text + "\n", with_meta=True)
    except UnexpectedInput as error:
        line = error.line if isinstance(error.line, int) and error.line > 0 else None
        raise ReadError(FILE, "this is not Terraform the reader can parse", line) from error
    except (VisitError, RecursionError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise ReadError(FILE, "this is not Terraform the reader can parse") from error


def read(text: str) -> Estate:
    parsed = _parse(text)
    estate = Estate(text)
    for block in parsed.get("locals", []):
        for key, value in block.items():
            if not key.startswith("__"):
                estate.values["local", key] = value
    for block in parsed.get("variable", []):
        for key, body in block.items():
            if isinstance(body, dict) and body.get("default") is not None:
                estate.values["var", key] = body["default"]
    for block in parsed.get("terraform", []):
        if "cloud" in block:
            estate.has_other_backend = True
        for backend in blocks(block, "backend"):
            for kind, body in backend.items():
                if kind == "s3":
                    estate.backend = body
                elif not kind.startswith("__"):
                    estate.has_other_backend = True
    for block in parsed.get("provider", []):
        body = block.get("aws")
        if isinstance(body, dict):
            alias = body.get("alias") or ""
            estate.providers[alias] = estate.literal(body.get("region"))
            tags = estate.resolve(first(body, "default_tags").get("tags"))
            estate.default_tags[alias] = tags if isinstance(tags, dict) else {}
    if not estate.providers.get(""):
        raise ReadError(FILE, 'no provider "aws" block with a region that can be read')
    for block in parsed.get("module", []):
        for name in block:
            estate.notes.append(f"module.{name} is not opened. What it creates is not judged.")
    for block in parsed.get("resource", []):
        for kind, named in block.items():
            if not isinstance(named, dict):
                continue
            for name, body in named.items():
                if isinstance(body, dict):
                    _add(estate, kind, name, body)
    return estate


def _add(estate: Estate, kind: str, name: str, body: dict) -> None:
    estate.addresses.add(f"{kind}.{name}")
    count = estate.literal(body.get("count", 1))
    if count == 0:
        return
    if "for_each" in body and kind != "aws_ecr_repository":
        estate.notes.append(f"{kind}.{name} uses for_each. Names built from each.key are not read.")
    alias = re.sub(r"^\$\{aws\.?|\}$", "", str(body.get("provider", "")))
    region = estate.literal(body["region"]) if "region" in body else estate.providers.get(alias)
    line, end = body.get("__start_line__", 0), body.get("__end_line__", 0)
    sure = isinstance(count, int) and "for_each" not in body
    estate.resources.append(Resource(kind, name, body, line, end, region, sure))


def tags_of(estate: Estate, resource: Resource) -> dict:
    alias = re.sub(r"^\$\{aws\.?|\}$", "", str(resource.body.get("provider", "")))
    own = estate.resolve(resource.body.get("tags"))
    return {**estate.default_tags.get(alias, {}), **(own if isinstance(own, dict) else {})}
