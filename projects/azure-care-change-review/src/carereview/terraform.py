"""Reads the Terraform files into a flat list of resources with the regions each one is built in."""

import io
import re
from dataclasses import dataclass
from pathlib import Path

import hcl2

INFRA = Path(__file__).parent / "infra"
FILES = tuple(sorted(p.name for p in INFRA.glob("*.tf")))


class TerraformError(ValueError):
    pass


@dataclass(frozen=True)
class Resource:
    type: str
    name: str
    body: dict
    regions: frozenset

    @property
    def address(self) -> str:
        return f"{self.type}.{self.name}"


def base_files() -> dict[str, str]:
    return {name: (INFRA / name).read_text() for name in FILES}


def block(body: dict, name: str) -> dict:
    value = body.get(name)
    return value[0] if isinstance(value, list) and value and isinstance(value[0], dict) else {}


def parse(files: dict[str, str]) -> list[Resource]:
    documents = []
    for name, text in files.items():
        try:
            documents.append(hcl2.load(io.StringIO(text + "\n")))
        except Exception as error:
            line = getattr(error, "line", None)
            where = f"{name}, line {line}" if line else name
            raise TerraformError(f"Terraform does not parse: {where}") from error

    local_values: dict = {}
    for document in documents:
        for entry in document.get("locals", []):
            local_values.update(entry)

    def region_keys(expression) -> frozenset:
        seen = set()
        while isinstance(expression, str):
            match = re.fullmatch(r"\$\{local\.(\w+)\}", expression)
            if not match or match[1] in seen:
                break
            seen.add(match[1])
            expression = local_values.get(match[1])
        if not isinstance(expression, dict):
            raise TerraformError("for_each must be a local map of regions, for example local.regions")
        return frozenset(expression)

    found = []
    for document in documents:
        for entry in document.get("resource", []):
            for kind, named in entry.items():
                for name, body in named.items():
                    regions = region_keys(body["for_each"]) if "for_each" in body else frozenset({"primary"})
                    found.append(Resource(kind, name, body, regions))
    return found


def of(resources: list[Resource], kind: str) -> list[Resource]:
    return [r for r in resources if r.type == kind]
