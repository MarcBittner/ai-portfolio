from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

CONTRACT_VERSION = "2026-12"


class InventoryEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: str = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_.-]+$", description="Sender-chosen id; also the idempotency key")
    type: Literal["consume", "restock", "adjust"]
    sku: str = Field(pattern=r"^[A-Z]{2,4}-\d{3,6}$", description="Supply item, e.g. GLV-1042")
    location: str = Field(pattern=r"^[A-Z0-9-]{3,16}$", description="Supply room, e.g. OR-3")
    quantity: int = Field(ge=-1000, le=1000, description="Units moved; consume and restock are positive, adjust may be negative")
    seq: int = Field(ge=1, description="Position in the sku+location stream, starting at 1")
    occurred_at: datetime


def signed_delta(ev: InventoryEvent) -> int:
    return -ev.quantity if ev.type == "consume" else ev.quantity


def stream_of(sku: str, location: str) -> str:
    return f"{sku}@{location}"


def payload_hash(raw: dict) -> str:
    return hashlib.sha256(json.dumps(raw, sort_keys=True, default=str).encode()).hexdigest()[:16]


def problems(raw: dict) -> list[dict]:
    try:
        InventoryEvent.model_validate(raw)
    except ValidationError as e:
        return [{"field": ".".join(str(p) for p in err["loc"]) or "(body)", "problem": err["msg"], "kind": err["type"]} for err in e.errors()]
    ev = InventoryEvent.model_validate(raw)
    if ev.type != "adjust" and ev.quantity <= 0:
        return [{"field": "quantity", "problem": f"{ev.type} needs a positive quantity", "kind": "contract"}]
    return []


def json_schema() -> dict:
    schema = InventoryEvent.model_json_schema()
    schema["x-contract-version"] = CONTRACT_VERSION
    return schema
