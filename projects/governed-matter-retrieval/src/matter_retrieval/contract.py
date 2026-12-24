import hashlib
import re
from datetime import date
from pathlib import Path

import yaml

HERE = Path(__file__).parent / "contracts"


def load(name: str) -> dict:
    return yaml.safe_load((HERE / f"{name}.yaml").read_text())


def content_hash(body: str) -> str:
    return hashlib.sha256(re.sub(r"\s+", " ", body).strip().lower().encode()).hexdigest()


def violations(doc: dict, contract: dict, seen: dict[str, str]) -> list[str]:
    out = [f"missing {f}" for f in contract["required"] if not doc.get(f)]
    for field, allowed in contract["allowed"].items():
        if doc.get(field) and doc[field] not in allowed:
            out.append(f"{field} '{doc[field]}' is not an allowed value")
    for field in contract["dates"]:
        if doc.get(field):
            try:
                date.fromisoformat(doc[field])
            except ValueError:
                out.append(f"{field} '{doc[field]}' is not an ISO date")
    if contract.get("unique_content") and doc.get("body"):
        first = seen.get(content_hash(doc["body"]))
        if first:
            out.append(f"same content as {first}")
    return out
