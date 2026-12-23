"""The contract for one message from a station gateway, and the shift it must fall inside."""
from datetime import datetime, timedelta
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

SHIFT_START = datetime(2026, 1, 15, 10, 0)
SHIFT_MINUTES = 480
TARGET_SECONDS = {"fries": 180, "nuggets": 210, "tenders": 300}
LATE_AFTER = 20
FAULTS = {
    "VISION_BLOCKED": ("Camera view blocked", "Wipe the camera window and check the hood light."),
    "BASKET_JAM": ("Basket jam", "Clear the basket rail and reseat the basket."),
    "OIL_PROBE": ("Oil temperature probe", "Check the probe and its cable before the next cook."),
}


class Message(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1, max_length=60)
    at: datetime
    kind: Literal["heartbeat", "fault", "recovered", "basket"]
    code: str | None = None
    item: str | None = None
    cook_seconds: int | None = Field(default=None, ge=1, le=1800)

    @model_validator(mode="after")
    def fields_for_kind(self):
        if self.at.tzinfo is not None:
            raise ValueError("at must be store-local time without a zone")
        if not SHIFT_START <= self.at < SHIFT_START + timedelta(minutes=SHIFT_MINUTES):
            raise ValueError("at is outside the shift")
        if self.kind == "fault" and self.code not in FAULTS:
            raise ValueError("unknown fault code")
        if self.kind == "basket" and (self.item not in TARGET_SECONDS or self.cook_seconds is None):
            raise ValueError("basket needs a known item and cook_seconds")
        return self

    @property
    def minute(self) -> int:
        return int((self.at - SHIFT_START).total_seconds() // 60)


def clock(minute: int) -> str:
    return f"{SHIFT_START + timedelta(minutes=minute):%H:%M}"
