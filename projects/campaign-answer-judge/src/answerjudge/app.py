import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import report
from .judge import train

WEB = Path(__file__).parent / "web"


class Label(BaseModel):
    id: str = Field(pattern=r"^[ab]-\d{3}$")
    accurate: bool
    grounded: bool
    useful: bool


class Setup(BaseModel):
    writer: Literal["a", "b"] = "a"
    b_labels: Literal[0, 40, 80] = 0
    my_labels: Annotated[list[Label], Field(max_length=40)] = []

    def args(self) -> tuple:
        mine = {m.id: (m.id, m.accurate, m.grounded, m.useful) for m in self.my_labels}
        return self.writer, self.b_labels, tuple(mine[i] for i in sorted(mine))


@asynccontextmanager
async def warm(_: FastAPI):
    train()
    yield


app = FastAPI(title="campaign-answer-judge", lifespan=warm)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/api/agreement")
def agreement(setup: Setup) -> dict:
    return report.agreement(*setup.args())


@app.post("/api/answers")
def answers(setup: Setup) -> list[dict]:
    return report.answers(*setup.args())


@app.post("/api/search")
def search(setup: Setup) -> dict:
    return report.search(*setup.args())


@app.get("/")
def page() -> FileResponse:
    return FileResponse(WEB / "index.html")


def main() -> None:
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
