import os
import time
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, model_validator

from . import opener

app = FastAPI(title="Review hours and promises", docs_url=None, redoc_url=None)
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
PER_HOUR = 60
limiter: list[float] = []


class Topic(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=40, pattern=r"^[\w][\w .'\-]*$")
    kind: Literal["fast-read", "carries", "missing-evidence", "no-reviews"]
    values: dict[str, Annotated[int, Field(ge=0, le=10_000_000)]]

    @model_validator(mode="after")
    def fields_fit_the_kind(self) -> "Topic":
        if set(self.values) != set(opener.FIELDS[self.kind]):
            raise ValueError(f"{self.kind} needs {', '.join(opener.FIELDS[self.kind])}")
        return self


def within_limit() -> bool:
    now = time.monotonic()
    limiter[:] = [t for t in limiter if now - t < 3600]
    if len(limiter) >= PER_HOUR:
        return False
    limiter.append(now)
    return True


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/api/opener")
def write_opener(topic: Topic) -> dict:
    allowed = not os.environ.get("LLM_GATEWAY_URL") or within_limit()
    return opener.write(topic.name, topic.kind, topic.values, allowed)


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True))
