from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from .check import SERVICES, Busy, check

app = FastAPI(title="Beanstalk to EKS move check")
PAGE = Path(__file__).parent / "web" / "index.html"


class Choice(BaseModel):
    service: str = Field(max_length=20)
    fixes: list[str] = Field(default_factory=list, max_length=8)
    changes: list[str] = Field(default_factory=list, max_length=1)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def page():
    return PAGE.read_text()


@app.get("/api/services")
def services():
    return SERVICES


@app.post("/api/check")
def run(choice: Choice):
    try:
        return check(choice.service, choice.fixes, choice.changes)
    except ValueError as error:
        raise HTTPException(422, str(error)) from None
    except Busy as error:
        raise HTTPException(409, str(error)) from None
    except RuntimeError as error:
        raise HTTPException(424, f"The two copies could not be run: {error}") from None
