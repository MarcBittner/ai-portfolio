from pathlib import Path
from typing import Literal

from fastapi import Cookie, FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import board

STATIC = Path(__file__).parent / "static"
Choice = Literal["none", "small", "pickup", "van"]


class Plan(BaseModel):
    choice: Choice


class Truck(BaseModel):
    choice: Choice
    truck: int = Field(ge=1, le=99)


class Load(BaseModel):
    truck: int = Field(ge=1, le=99)
    places: dict[Literal["1", "2", "3", "4", "5", "6", "7", "8", "9"], str] = Field(max_length=9)


class Approve(BaseModel):
    choice: Choice
    number: int = Field(ge=1, le=10**9)
    trucks: list[Load] = Field(min_length=1, max_length=7)


def create_app():
    app = FastAPI(title="Car hauler load planner")

    @app.exception_handler(board.Refused)
    def refused(_, error):
        return JSONResponse({"message": error.message}, status_code=error.status)

    @app.exception_handler(RequestValidationError)
    def unreadable(_: Request, __):
        return JSONResponse({"message": "That request could not be read. Reset sample data and try again."},
                            status_code=422)

    @app.get("/health")
    def health():
        return {"ok": True}

    @app.get("/api/yard")
    def yard():
        return board.yard_view()

    @app.post("/api/plan")
    def plan(body: Plan, response: Response, shown: str = Cookie("")):
        # The visitor's plan number lives in their own cookie, so the server keeps nothing.
        number = int(shown.split(":")[0]) + 1 if shown.split(":")[0].isdigit() and len(shown) < 20 else 1
        view = board.plan_view(body.choice)
        response.set_cookie("shown", f"{number}:{body.choice}", httponly=True, samesite="strict")
        return {"number": number, **view}

    @app.post("/api/truck")
    def truck(body: Truck):
        return board.truck_view(body.choice, body.truck)

    @app.post("/api/approve")
    def approve(body: Approve, shown: str = Cookie("")):
        if shown != f"{body.number}:{body.choice}":
            why = "The plan was changed in another tab after you saw it." if shown else "There is no plan yet."
            raise board.Refused(409, f"Not approved. {why} Press Plan today's trucks again.")
        return {"sheets": board.sheets(body.choice, [load.model_dump() for load in body.trucks])}

    @app.get("/api/practice")
    def practice():
        return board.practice()

    @app.post("/api/reset")
    def reset(response: Response):
        response.delete_cookie("shown")
        return {"ok": True}

    @app.get("/")
    def page():
        return FileResponse(STATIC / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app
