"""Serves the built page and passes test prompts to a language model. Keeps nothing."""

import asyncio
import os

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

SYSTEM = (
    "You write short campaign ideas for an advertising agency. Use only what the request says. "
    "Never add figures, results or client names that are not in it. Copy text in [square brackets] exactly "
    "as it is written. Plain text, under 110 words."
)
PAGE_POLICY = (
    "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
    "object-src 'none'; base-uri 'none'; form-action 'none'"
)
# Pasted workflows bring their own code. It runs in a worker that may evaluate it but has no way out.
WORKER_POLICY = "default-src 'none'; script-src 'self' 'unsafe-eval'; connect-src 'none'"


# The page waits for one answer at a time, so a visitor must not stand behind others for long.
QUEUE_SECONDS = 5


class Prompt(BaseModel):
    prompt: str = Field(min_length=1, max_length=8000)


class ModelError(Exception):
    pass


async def ask_model(url: str, prompt: str) -> tuple[str, str]:
    payload = {
        "model": os.environ.get("LLM_MODEL", "default"),
        "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}],
        "max_tokens": 260,
    }
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(20, connect=5)) as http:
            r = await http.post(f"{url.rstrip('/')}/v1/chat/completions", json=payload)
    except httpx.TimeoutException as e:
        raise ModelError("the test model did not answer in time") from e
    except (httpx.HTTPError, httpx.InvalidURL) as e:
        raise ModelError("the test model could not be reached") from e
    if r.status_code == 429:
        raise ModelError("the test model's allowance is used up for now")
    if r.status_code != 200:
        raise ModelError(f"the test model gave error {r.status_code}")
    try:
        body = r.json()
        text = body["choices"][0]["message"]["content"].strip()
        label = str(body.get("x_label") or body.get("model") or "name not given")
        offline = body.get("x_tier") == "offline"
    except (ValueError, KeyError, IndexError, TypeError, AttributeError) as e:
        raise ModelError("the test model's answer could not be read") from e
    if offline:
        raise ModelError("no model is available right now")
    return text, label


def create_app() -> FastAPI:
    app = FastAPI(title="Brief workflow preflight", docs_url=None, redoc_url=None, openapi_url=None)
    slots = asyncio.Semaphore(4)

    @app.middleware("http")
    async def policy(request: Request, call_next):
        response = await call_next(request)
        worker = request.url.path.startswith("/assets/run.worker")
        response.headers["content-security-policy"] = WORKER_POLICY if worker else PAGE_POLICY
        if response.status_code == 200 and request.url.path.startswith("/assets/"):
            # These names change with their content.
            response.headers["cache-control"] = "public, max-age=31536000, immutable"
        elif request.url.path == "/":
            response.headers["cache-control"] = "no-cache"
        response.headers["x-content-type-options"] = "nosniff"
        response.headers["referrer-policy"] = "no-referrer"
        return response

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.post("/api/draft")
    async def draft(body: Prompt):
        url = os.environ.get("LLM_GATEWAY_URL", "").strip()
        if not url:
            return {"text": "", "label": "", "reason": "no model is connected"}
        try:
            try:
                await asyncio.wait_for(slots.acquire(), QUEUE_SECONDS)
            except TimeoutError as e:
                raise ModelError("the test model is busy with other visitors") from e
            try:
                text, label = await ask_model(url, body.prompt)
            finally:
                slots.release()
        except ModelError as e:
            return JSONResponse({"text": "", "label": "", "reason": str(e)}, status_code=424)
        return {"text": text, "label": label, "reason": ""}

    dist = os.environ.get("WEB_DIST", "web/dist")
    if os.path.isdir(dist):
        app.mount("/", StaticFiles(directory=dist, html=True), name="web")
    return app


app = create_app()
