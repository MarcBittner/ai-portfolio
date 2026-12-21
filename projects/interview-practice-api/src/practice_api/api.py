from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator, model_validator

from . import core, db, jobs, security
from .cache import TTLCache
from .security import Identity

STATIC_DIR = Path(__file__).parent / "static"


class SessionIn(BaseModel):
    topic: str = Field(min_length=1, max_length=40)
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    size: int = Field(default=5, ge=1, le=20)

    @field_validator("topic")
    @classmethod
    def clean_topic(cls, value: str) -> str:
        return value.strip().lower()


class AnswerIn(BaseModel):
    item_id: int = Field(ge=1)
    selected_index: int = Field(ge=0, le=5)


class QuestionIn(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    body: str = Field(min_length=10, max_length=1000)
    topic: str = Field(min_length=1, max_length=40)
    difficulty: Literal["easy", "medium", "hard"]
    tags: list[str] = Field(default_factory=list, max_length=5)
    choices: list[str] = Field(min_length=2, max_length=6)
    answer_index: int = Field(ge=0)

    @field_validator("title", "body")
    @classmethod
    def clean_text(cls, value: str) -> str:
        if any(ord(ch) < 32 for ch in value):
            raise ValueError("control characters are not allowed")
        cleaned = " ".join(value.split())
        if len(cleaned) < 3:
            raise ValueError("text must contain at least 3 non-space characters")
        return cleaned

    @field_validator("topic")
    @classmethod
    def clean_question_topic(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if cleaned not in db.TOPICS:
            raise ValueError(f"unknown topic; allowed: {', '.join(db.TOPICS)}")
        return cleaned

    @field_validator("tags")
    @classmethod
    def clean_tags(cls, tags: list[str]) -> list[str]:
        cleaned = []
        for tag in tags:
            item = tag.strip().lower()
            if not item or len(item) > 24 or any(ch in item for ch in "\n\r\t"):
                raise ValueError("each tag must be 1-24 characters without control characters")
            cleaned.append(item)
        return cleaned

    @field_validator("choices")
    @classmethod
    def clean_choices(cls, choices: list[str]) -> list[str]:
        cleaned = []
        for choice in choices:
            item = " ".join(choice.split())
            if not 1 <= len(item) <= 120:
                raise ValueError("each choice must be 1-120 characters")
            cleaned.append(item)
        if len(set(cleaned)) != len(cleaned):
            raise ValueError("choices must be distinct")
        return cleaned

    @model_validator(mode="after")
    def check_answer_index(self) -> QuestionIn:
        if self.answer_index >= len(self.choices):
            raise ValueError("answer_index must be a valid choice index")
        return self


def get_identity(
    request: Request,
    authorization: Annotated[str | None, Header()] = None,
) -> Identity:
    token = ""
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    db_path = request.app.state.db_path
    if not token:
        core.audit(db_path, "anonymous", "auth", "request", "deny", "missing bearer token")
        raise HTTPException(status_code=401, detail="missing bearer token", headers={"WWW-Authenticate": "Bearer"})
    identity = security.authenticate(db_path, token)
    if identity is None:
        core.audit(db_path, "anonymous", "auth", "request", "deny", "invalid token presented")
        raise HTTPException(status_code=401, detail="invalid token", headers={"WWW-Authenticate": "Bearer"})
    return identity


IdentityDep = Annotated[Identity, Depends(get_identity)]


def create_app(
    db_path: str | None = None,
    *,
    start_worker: bool = True,
    seed_questions: int = 8000,
    seed_attempts: int = 4000,
) -> FastAPI:
    path = str(db_path or db.DEFAULT_DB_PATH)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        db.init_db(path, question_count=seed_questions, history_attempts=seed_attempts)
        worker = None
        if start_worker:
            worker = jobs.JobWorker(path)
            worker.start()
        app.state.worker = worker
        try:
            yield
        finally:
            if worker is not None:
                worker.stop()

    app = FastAPI(title="Interview Practice API", version="1.0.0", lifespan=lifespan)
    app.state.db_path = path
    app.state.cache = TTLCache(ttl=30.0, max_entries=512)
    app.state.worker = None

    @app.exception_handler(core.ApiProblem)
    async def _problem_handler(_request: Request, exc: core.ApiProblem) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "service": "interview-practice-api"}

    @app.get("/api/meta")
    def meta(request: Request) -> dict:
        db_path = request.app.state.db_path
        conn = db.connect(db_path)
        try:
            question_count = int(conn.execute("SELECT COUNT(*) FROM questions").fetchone()[0])
            learners = conn.execute("SELECT id, handle, role, email FROM learners ORDER BY id").fetchall()
            jobs_by_status = {r["status"]: int(r["n"]) for r in conn.execute("SELECT status, COUNT(*) AS n FROM jobs GROUP BY status").fetchall()}
            attempts = int(conn.execute("SELECT COUNT(*) FROM attempts").fetchone()[0])
        finally:
            conn.close()
        return {
            "service": "interview-practice-api",
            "question_count": question_count,
            "topics": list(db.TOPICS),
            "difficulties": list(db.DIFFICULTIES),
            "attempts": attempts,
            "jobs": jobs_by_status,
            "cache": request.app.state.cache.stats(),
            "identities": [
                {"id": int(r["id"]), "handle": r["handle"], "role": r["role"], "email_masked": security.mask_email(r["email"])}
                for r in learners
            ],
            "note": "Synthetic question bank and synthetic identities; tokens are stored as SHA-256 hashes.",
        }

    @app.get("/api/questions")
    def list_questions(
        request: Request,
        topic: Annotated[str | None, Query(max_length=40)] = None,
        difficulty: Annotated[str | None, Query(max_length=10)] = None,
        q: Annotated[str | None, Query(max_length=60)] = None,
        limit: Annotated[int, Query(ge=1, le=50)] = 20,
        offset: Annotated[int, Query(ge=0, le=1000)] = 0,
    ) -> dict:
        topic_clean = topic.strip().lower() if topic else None
        if topic_clean is not None and topic_clean not in db.TOPICS:
            raise core.ApiProblem(422, f"unknown topic; allowed: {', '.join(db.TOPICS)}")
        diff_clean = difficulty.strip().lower() if difficulty else None
        if diff_clean is not None and diff_clean not in db.DIFFICULTIES:
            raise core.ApiProblem(422, "difficulty must be one of: easy, medium, hard")
        q_clean = q.strip() if q else None
        cache: TTLCache = request.app.state.cache
        key = None
        if q_clean is None:
            key = f"questions:{topic_clean}:{diff_clean}:{limit}:{offset}"
            cached = cache.get(key)
            if cached is not None:
                return {**cached, "cache": "hit", "query_ms": 0.0, "db_queries": 0}
        rows, elapsed_ms = core.query_questions(request.app.state.db_path, topic_clean, diff_clean, q_clean, limit, offset)
        body = {
            "items": rows,
            "count": len(rows),
            "limit": limit,
            "offset": offset,
            "filters": {"topic": topic_clean, "difficulty": diff_clean, "q": q_clean},
        }
        if key is not None:
            cache.set(key, body)
        return {**body, "cache": "miss" if key is not None else "bypass", "query_ms": round(elapsed_ms, 4), "db_queries": 1}

    @app.get("/api/questions/{question_id}")
    def get_question(question_id: int, request: Request) -> dict:
        question = core.get_question(request.app.state.db_path, question_id)
        if question is None:
            raise core.ApiProblem(404, "question not found")
        return {"question": question}

    @app.post("/api/questions", status_code=201)
    def add_question(payload: QuestionIn, request: Request, ident: IdentityDep) -> dict:
        db_path = request.app.state.db_path
        if ident.role != "admin":
            core.audit(db_path, ident.handle, "question.create", "questions", "deny", f"role {ident.role} cannot create question content")
            raise HTTPException(status_code=403, detail="admin role required")
        created = core.create_question(db_path, payload.model_dump())
        cleared = request.app.state.cache.clear_prefix("questions:")
        core.audit(
            db_path,
            ident.handle,
            "question.create",
            f"question:{created['id']}",
            "created",
            f"admin {ident.handle} ({ident.email_masked}) created question {created['id']}; cache keys cleared={cleared}",
        )
        return {"question": created, "cache_keys_cleared": cleared}

    @app.post("/api/sessions", status_code=201)
    def start_session(payload: SessionIn, request: Request, ident: IdentityDep) -> dict:
        return core.create_session(request.app.state.db_path, ident, payload.topic, payload.difficulty, payload.size)

    @app.get("/api/sessions/{session_id}")
    def read_session(session_id: int, request: Request, ident: IdentityDep) -> dict:
        return core.get_session(request.app.state.db_path, ident, session_id)

    @app.post("/api/sessions/{session_id}/answers")
    def answer_item(session_id: int, payload: AnswerIn, request: Request, ident: IdentityDep) -> dict:
        return core.submit_answer(request.app.state.db_path, ident, session_id, payload.item_id, payload.selected_index)

    @app.get("/api/progress")
    def read_progress(request: Request, ident: IdentityDep) -> dict:
        return core.get_progress(request.app.state.db_path, ident)

    @app.get("/api/jobs/{job_id}")
    def read_job(job_id: int, request: Request, ident: IdentityDep) -> dict:
        return core.get_job(request.app.state.db_path, ident, job_id)

    @app.get("/api/review/summary")
    def read_review_summary(request: Request, ident: IdentityDep) -> dict:
        return core.review_summary(request.app.state.db_path, ident)

    @app.get("/api/audit")
    def read_audit(request: Request, ident: IdentityDep) -> dict:
        return core.list_audit(request.app.state.db_path, ident, limit=50)

    @app.get("/api/bench/search")
    def bench(request: Request, runs: Annotated[int, Query(ge=10, le=200)] = 60) -> dict:
        return core.bench_search(request.app.state.db_path, request.app.state.cache, runs=runs)

    if STATIC_DIR.is_dir():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    return app


app = create_app()
