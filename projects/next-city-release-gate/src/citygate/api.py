"""The page's API. Each visitor has their own copy of the releases, kept under a random cookie."""

import re
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from . import cities as city_files
from . import db, embed, release, writer

STATIC = Path(__file__).parent / "static"
COOKIE = "space"


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    cut: Literal["words40", "words80", "section"]
    keep_tables: bool
    synonyms: list[str] = Field(max_length=10)
    search: Literal["words", "meaning", "both"]
    rerank: bool


class Release(Settings):
    city: str = Field(max_length=40)


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid")
    as_city: str = Field(max_length=40)
    question: str = Field(min_length=3, max_length=200, pattern=r"^[^\x00]+$")


def create_app(cities: dict | None = None) -> FastAPI:
    cities = cities or city_files.load_cities()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.pool = db.pool(db.set_up(cities), size=8)
        embed.model()
        yield
        app.state.pool.close()

    app = FastAPI(title="Next city release gate", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    def visit_of(request: Request, response: Response, conn, reset=False) -> tuple[str, dict]:
        """This visitor's releases, locked so that two presses cannot run into each other."""
        space = request.cookies.get(COOKIE, "")
        if reset or not re.fullmatch(r"[0-9a-f]{24}", space):
            space = secrets.token_hex(12)
            response.set_cookie(COOKIE, space, httponly=True, samesite="lax", max_age=86400)
        conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (space,))
        row = conn.execute("SELECT data FROM visits WHERE space = %s", (space,)).fetchone()
        if row:
            return space, row["data"]
        visit = release.first_visit(conn, space, cities)
        conn.execute("INSERT INTO visits (space, data) VALUES (%s, %s)", (space, db.dumps(visit)))
        return space, visit

    def save(conn, space: str, visit: dict) -> None:
        conn.execute("UPDATE visits SET data = %s, touched = now() WHERE space = %s", (db.dumps(visit), space))

    def example(conn, space: str, visit: dict, key: str) -> dict:
        """The first question of the waiting city that misses, or its first one, answered as it stands."""
        city = cities[key]
        live = visit["live"]
        if key in live["cities"]:
            question = city.questions[0]["ask"]
            # No live model here, so a slow gateway can never hold up the first screen.
            result = release.run_question(
                conn, space, live["version"], city, live["settings"][key], live["shared"], question
            )
            return {**result, "served": True, "cut_parts": []}
        score = visit["scores"][key]
        result = next((q for q in score["questions"] if not q["passed"]), score["questions"][0])
        wanted = next(q for q in city.questions if q["ask"] == result["question"])
        right = None if result["passed"] or wanted.get("refuse") else {k: wanted[k] for k in ("section", "value")}
        return {**result, "right": right, "served": False, "cut_parts": (score["cut_piece"] or {}).get("parts", [])}

    def view(conn, space: str, visit: dict) -> dict:
        live = visit["live"]
        board = []
        for key, city in cities.items():
            score = visit["scores"][key]
            board.append({
                **{k: score[k] for k in ("key", "name", "passed", "missed", "total", "scores", "reason", "cut_piece")},
                "live": key in live["cities"],
                "units": city.units,
                "districts": list(city.districts),
                "questions": [
                    {k: q[k] for k in ("question", "answer", "passed", "why", "writer")} for q in score["questions"]
                ],
            })  # fmt: skip
        waiting = next((c for c in cities.values() if not c.live), list(cities.values())[-1])
        return {
            "board": board,
            "waiting": {
                "key": waiting.key,
                "name": waiting.name,
                "settings": visit["settings"].get(waiting.key, waiting.settings),
                "offered_synonyms": waiting.offered_synonyms,
            },
            "example": example(conn, space, visit, waiting.key),
            "version": live["version"],
            "can_roll_back": bool(visit["history"]),
            "shared": live["shared"],
            "last": visit["last"],
            "gateway": writer.gateway_configured(),
            "model": embed.MODEL_NAME,
        }

    def act(request: Request, response: Response, change=None, reset=False) -> dict:
        if reset or COOKIE not in request.cookies:
            db.forget_old_visitors()
        with app.state.pool.connection() as conn, conn.transaction():
            space, visit = visit_of(request, response, conn, reset)
            if change:
                change(conn, space, visit)
                save(conn, space, visit)
            return view(conn, space, visit)

    @app.get("/health")
    def health():
        with app.state.pool.connection() as conn:
            conn.execute("SELECT 1")
        return {"ok": True}

    @app.get("/api/state")
    def state(request: Request, response: Response):
        return act(request, response)

    @app.post("/api/reset")
    def reset(request: Request, response: Response):
        return act(request, response, reset=True)

    @app.post("/api/release")
    def do_release(body: Release, request: Request, response: Response):
        city = cities.get(body.city)
        if not city or city.live:
            raise HTTPException(422, "Only a waiting city can be released.")
        if not set(body.synonyms) <= set(city.offered_synonyms):
            raise HTTPException(422, "Pick synonym pairs from the list.")
        chosen = body.model_dump(exclude={"city"})
        return act(request, response, lambda c, s, v: release.release_city(c, s, cities, v, city.key, chosen))

    @app.post("/api/shared")
    def shared(request: Request, response: Response):
        return act(request, response, lambda c, s, v: release.change_shared(c, s, cities, v))

    @app.post("/api/rollback")
    def rollback(request: Request, response: Response):
        def change(conn, space, visit):
            if not visit["history"]:
                raise HTTPException(409, "There is no earlier version to go back to.")
            release.roll_back(conn, space, cities, visit)

        return act(request, response, change)

    @app.post("/api/ask")
    def ask(body: Question, request: Request, response: Response):
        """A question asked as one city, possibly about another one's district."""
        with app.state.pool.connection() as conn, conn.transaction():
            space, visit = visit_of(request, response, conn)
            live = visit["live"]
            if body.as_city not in live["cities"]:
                raise HTTPException(409, "That city is not live, so it serves no answers.")
            city = cities[body.as_city]
            other = next(
                (c for c in cities.values()
                 if c.key != city.key and any(re.search(rf"(?<![\w-]){re.escape(d)}(?![\w-])", body.question)
                                              for d in c.districts if d not in city.districts)),
                None,
            )  # fmt: skip
            proof = None
            if other:
                count = "SELECT count(*) AS n FROM chunks WHERE version = %s AND city = %s"
                db.scope(conn, space, city.key)
                seen = conn.execute(count, (live["version"], other.key)).fetchone()["n"]
                db.scope(conn, space, other.key)
                held = conn.execute(count, (live["version"], other.key)).fetchone()["n"]
                proof = {"city": other.name, "seen": seen, "held": held}
            result = release.run_question(
                conn, space, live["version"], city, live["settings"][city.key], live["shared"], body.question, live=True
            )
            return {**result, "as_name": city.name, "other": proof}

    @app.get("/")
    def page():
        return FileResponse(STATIC / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app
