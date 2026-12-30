from __future__ import annotations

from collections import Counter
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from photocheck import data, rules

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Photo Set Intake Check")


class Photo(BaseModel, extra="forbid"):
    name: str = Field(min_length=1, max_length=120)
    category: Literal["recent", "pose", "history"]
    taken_on: date | None = None
    width: int = Field(ge=1, le=100_000)
    height: int = Field(ge=1, le=100_000)
    brightness: float = Field(ge=0, le=255)
    sharpness: float = Field(ge=0, le=1_000_000)
    hash: str = Field(pattern=r"^[0-9a-f]{16}$")
    angle: Literal["up", "down", "left", "right"] | None = None


class PhotoSet(BaseModel, extra="forbid"):
    consent: bool
    adult: bool
    today: date
    bonus: bool = False
    photos: list[Photo] = Field(min_length=1, max_length=60)


def server_today() -> date:
    return datetime.now(UTC).date()


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/rules")
def get_rules():
    return {"categories": rules.CATEGORIES, "min_total": rules.MIN_TOTAL, "max_total": rules.MAX_TOTAL, "rate_cents": rules.RATE_CENTS,
            "bonus_percent": rules.BONUS_PERCENT}


@app.post("/api/check")
def check(body: PhotoSet):
    if not (body.consent and body.adult):
        raise HTTPException(403, "Nothing is checked without your consent and your confirmation that you are 18 or older.")
    # "today" is the visitor's local date, which can differ from UTC by a day.
    if abs(body.today - server_today()) > timedelta(days=1):
        raise HTTPException(422, "The date on this device is wrong.")
    return rules.check([p.model_dump() for p in body.photos], body.today, body.bonus)


@app.get("/api/samples")
def samples(today: date | None = None):
    now = server_today()
    return data.samples(today if today and abs(today - now) <= timedelta(days=1) else now)


@app.get("/api/batch")
def batch():
    today = server_today()
    rows, reasons = [], Counter()
    for s in data.samples(today):
        r = rules.check(s["photos"], today)
        rows.append({"who": s["who"], "note": s["note"], "ready": r["ready"], "accepted": r["accepted"], "rejected": r["rejected"],
                     "pay_cents": r["pay_cents"], "todo": r["todo"]})
        reasons.update("Duplicate photo" if w.startswith("Looks the same") else "Same head turn twice" if w.startswith("There is already") else w.split(":")[0].split(".")[0]
                       for p in r["photos"] for w in p["why"])
    return {"rows": rows, "reasons": reasons.most_common(), "payable_cents": sum(r["pay_cents"] for r in rows)}
