import threading
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import bench, llm
from .answer import ask
from .corpus import load_sections
from .launches import Desk
from .retrieval import Index, load_model, tokens

STATIC = Path(__file__).parent / "static"


class Question(BaseModel):
    question: str = Field(min_length=5, max_length=300)


class Review(BaseModel):
    decision: Literal["accept", "reject"]
    reviewer: str = Field(min_length=2, max_length=40)
    note: str = Field("", max_length=300)


class Close(BaseModel):
    reviewer: str = Field(min_length=2, max_length=40)
    evidence: str = Field(max_length=300)


class Sign(BaseModel):
    reviewer: str = Field(min_length=2, max_length=40)


class Keep(BaseModel):
    question: str = Field(min_length=5, max_length=300)
    reviewer: str = Field(min_length=2, max_length=40)


def create_app(model=None) -> FastAPI:
    index = Index(load_sections(), model or load_model())
    state = {"desk": Desk(index), "memory": {}}
    lock = threading.Lock()
    app = FastAPI(title="Launch compliance review desk")

    def guard(fn):
        with lock:
            try:
                return fn(state["desk"])
            except (KeyError, StopIteration):
                raise HTTPException(404, "not found") from None
            except ValueError as e:
                raise HTTPException(409, str(e)) from None

    @app.get("/health")
    def health():
        return {"status": "ok", "sections": len(index.sections)}

    @app.get("/api/launches")
    def launches():
        return guard(lambda d: d.launches())

    @app.post("/api/requirements/{item_id}/review")
    def review(item_id: str, body: Review):
        return guard(lambda d: d.review(item_id, body.decision, body.reviewer, body.note))

    @app.post("/api/requirements/{item_id}/close")
    def close(item_id: str, body: Close):
        return guard(lambda d: d.close(item_id, body.reviewer, body.evidence))

    @app.post("/api/launches/{launch_id}/sign")
    def sign(launch_id: str, body: Sign):
        guard(lambda d: d.sign(launch_id, body.reviewer))
        return {"signed_by": body.reviewer}

    @app.post("/api/ask")
    def answer(body: Question):
        result = ask(index, body.question)
        result["reviewed"] = state["memory"].get(" ".join(tokens(body.question)))
        return result

    @app.post("/api/keep")
    def keep(body: Keep):
        result = ask(index, body.question)
        if not result["found"]:
            raise HTTPException(409, "There is no answer to confirm.")

        def save(desk):
            state["memory"][" ".join(tokens(body.question))] = {"reviewer": body.reviewer, "answer": result["answer"]}
            desk.audit.add(body.reviewer, "confirmed answer", result["answer"][0]["section"], body.question)
            return {"saved": True}

        return guard(save)

    @app.post("/api/draft")
    def draft(body: Question, request: Request):
        result = ask(index, body.question)
        if not result["found"]:
            raise HTTPException(409, "No draft: the policy files do not support an answer.")
        passages = {h["id"]: index.by_id[h["id"]].text for h in result["hits"][:3]}
        prompt = "\n".join(f"[{k}] {v}" for k, v in passages.items()) + f"\nQuestion: {body.question}"
        visitor = request.headers.get("x-forwarded-for", "local").split(",")[0]
        try:
            text, label = llm.complete(prompt, visitor)
        except (OSError, RuntimeError, ValueError, KeyError, IndexError) as e:
            return {"available": False, "reason": str(e)[:200]}
        checks = llm.check_draft(text, passages)
        return {"available": True, "label": label, "sentences": checks,
                "passed": bool(checks) and all(c["supported"] for c in checks)}

    @app.post("/api/benchmark")
    def benchmark():
        return bench.run(index)

    @app.get("/api/audit")
    def audit():
        return guard(lambda d: {"intact": d.audit.intact(), "entries": d.audit.entries[::-1][:50]})

    @app.post("/api/reset")
    def reset():
        with lock:
            state["desk"], state["memory"] = Desk(index), {}
        return {"ok": True}

    @app.get("/")
    def home():
        return FileResponse(STATIC / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app
