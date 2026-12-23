import json
import re
from dataclasses import dataclass
from importlib import resources

import hcl2

ENVIRONMENTS = json.loads(resources.files("envgate").joinpath("data/environments.json").read_text())
BASELINE = resources.files("envgate").joinpath("data/main.tf").read_text()


class TerraformError(ValueError):
    pass


@dataclass(frozen=True)
class Resource:
    type: str
    name: str
    body: dict

    @property
    def address(self) -> str:
        return f"{self.type}.{self.name}"


def _clean(value, variables):
    if isinstance(value, dict):
        return {k.strip('"'): _clean(v, variables) for k, v in value.items() if k != "__is_block__"}
    if isinstance(value, list):
        return [_clean(v, variables) for v in value]
    if isinstance(value, str):
        ref = re.fullmatch(r"\$\{var\.(\w+)\}", value)
        if ref:
            return variables.get(ref.group(1), value)
        return value[1:-1] if len(value) > 1 and value[0] == value[-1] == '"' else value
    return value


def parse(text: str, env: str) -> dict[str, Resource]:
    try:
        tree = hcl2.loads(text if text.endswith("\n") else text + "\n")
    except Exception as exc:  # the parser raises several unrelated exception types
        first = str(exc).strip().splitlines()
        raise TerraformError(f"Terraform did not parse: {first[0] if first else type(exc).__name__}") from exc
    found: dict[str, Resource] = {}
    for block in tree.get("resource", []):
        for rtype, named in block.items():
            for name, body in named.items():
                if name == "__is_block__":
                    continue
                res = Resource(rtype.strip('"'), name.strip('"'), _clean(body, ENVIRONMENTS[env]))
                if res.address in found:
                    raise TerraformError(f"{res.address} is declared twice")
                found[res.address] = res
    if not found:
        raise TerraformError("No resources found")
    return found


def block_span(text: str, address: str) -> tuple[int, int]:
    rtype, name = address.split(".", 1)
    start = re.search(rf'^resource\s+"{re.escape(rtype)}"\s+"{re.escape(name)}"\s*\{{', text, re.MULTILINE)
    if not start:
        raise TerraformError(f"{address} is not in the file")
    depth = 0
    for i in range(start.end() - 1, len(text)):
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        if depth == 0:
            return start.start(), i + 1
    raise TerraformError(f"{address} is not closed")
