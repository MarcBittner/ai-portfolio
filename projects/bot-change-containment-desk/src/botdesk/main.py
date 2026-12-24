import os
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import Field

from . import ai, sample
from .casetext import BadText, parse, write
from .dialog import talk
from .gate import evaluate, revert
from .models import Bundle, Case, Design, Short, Strict, Text
from .suggest import suggest, try_phrases

app = FastAPI(title="Bot change containment desk")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
MAX_BODY = 600_000
FIELD = {"published": "Bot publicado", "draft": "Borrador", "cases": "Conversaciones", "intents": "tema", "name": "nombre",
         "phrases": "frases", "phrase": "Frase", "reply": "respuesta", "facts": "política", "queue": "cola", "threshold":
         "umbral de confianza", "margin": "margen entre temas", "max_fallbacks": "intentos de aclarar",
         "max_slot_retries": "intentos para pedir un dato", "alert_words": "palabras de alerta", "alert_queue":
         "cola de alerta", "messages": "Mensajes", "text": "Texto", "note": "Nota", "title": "título", "data": "datos"}


class Chat(Strict):
    design: Design
    messages: list[Text] = Field(max_length=20)


class Revert(Strict):
    published: Design
    draft: Design
    key: Short


class Suggest(Strict):
    design: Design
    intent: Short
    cases: list[Case] = Field(max_length=120)


class TryPhrase(Suggest):
    phrase: Text


class CaseText(Strict):
    design: Design
    cases: list[Case] = Field(max_length=120)
    text: Annotated[str, Field(max_length=60_000)] = ""


class Publish(Bundle):
    version: Short
    note: Annotated[str, Field(max_length=400)] = ""


@app.middleware("http")
async def limit_body(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"detail": "Falta el tamaño del contenido."}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"detail": "El contenido es demasiado grande."}, 413)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, e: RequestValidationError) -> JSONResponse:
    first = e.errors()[0]
    where = " › ".join(FIELD.get(x, "") if isinstance(x, str) else f"n.º {x + 1}" for x in first["loc"]
                       if isinstance(x, int) or x in FIELD)
    text = first["msg"].removeprefix("Value error, ")
    limits = first.get("ctx") or {}
    known = {"string_too_short": "no puede quedar vacío", "too_short": "le faltan elementos",
             "string_too_long": f"pasa de {limits.get('max_length')} caracteres",
             "too_long": f"pasa de {limits.get('max_length')} elementos", "missing": "falta",
             "less_than_equal": f"debe ser {limits.get('le')} o menos",
             "greater_than_equal": f"debe ser {limits.get('ge')} o más"}
    return JSONResponse({"detail": f"{where}: {known.get(first['type'], text)}" if where else text}, 422)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample() -> dict:
    return {**sample.bundle().model_dump(), "model": ai.configured()}


@app.post("/api/evaluate")
def post_evaluate(b: Bundle) -> dict:
    return evaluate(b)


@app.post("/api/revert")
def post_revert(b: Revert) -> Design:
    try:
        return revert(b.published, b.draft, b.key)
    except KeyError:
        raise HTTPException(409, "Ese cambio ya no está en el borrador.") from None


@app.post("/api/chat")
def post_chat(b: Chat) -> list[dict]:
    return talk(b.design, b.messages)


def need_intent(b: Suggest) -> None:
    if not b.design.intent(b.intent):
        raise HTTPException(422, "Ese tema no existe en el borrador.")


@app.post("/api/suggest")
def post_suggest(b: Suggest) -> dict:
    need_intent(b)
    return suggest(b.design, b.intent, b.cases)


@app.post("/api/try-phrase")
def post_try(b: TryPhrase) -> dict:
    need_intent(b)
    return try_phrases(b.design, b.intent, [b.phrase], b.cases)[0]


@app.post("/api/cases/parse")
def post_parse(b: CaseText) -> list[Case]:
    try:
        found = parse(b.text, b.design, {c.id for c in b.cases})
    except BadText as e:
        raise HTTPException(422, str(e)) from None
    if len(found) + len(b.cases) > 120:
        raise HTTPException(422, "La batería admite hasta 120 conversaciones.")
    return found


@app.post("/api/cases/export")
def post_export(b: CaseText) -> dict:
    return {"text": write(b.cases, b.design)}


@app.post("/api/publish")
def post_publish(b: Publish) -> dict:
    """The gate runs again here, so the button in the browser is only a convenience."""
    report = evaluate(b)
    if report["verdict"] == "unchanged":
        raise HTTPException(409, "El borrador es igual al bot publicado.")
    if report["verdict"] == "blocked":
        why = [c["label"].lower() for c in report["checks"] if c["state"] == "block"]
        raise HTTPException(409, f"No se publica: {', '.join(why)}.")
    return {"design": b.draft.model_dump(), "summary": report["draft"], "release_note": release_note(b, report)}


def release_note(b: Publish, r: dict) -> str:
    a, z, title = r["published"], r["draft"], {c.id: c.title for c in b.cases}
    failing = [c for c in r["cases"] if not c["draft"]["grade"].startswith("ok_")]
    lines = [f"# {b.version}", "", b.note or "Sin nota.", "", "## Qué cambió", ""]
    lines += [f"- {c['label']}: {c['before']} → {c['after']}. {c['advice']}" for c in r["changes"]]
    lines += ["", "## Resultado en la batería", "", "| Medida | Antes | Después |", "|---|---|---|"]
    lines += [f"| {n} | {a[k]} | {z[k]} |" for n, k in (
        ("Contención del tablero", "contained"), ("Resueltas de verdad por el bot", "resolved"),
        ("Contención falsa", "false_containment"), ("Conversaciones que terminan bien", "good"),
        ("Costo al mes (pesos)", "cost"))]
    lines += ["", "## Reglas", ""] + [f"- {c['label']}: {c['detail']}" for c in r["checks"]]
    lines += ["", "## Pendiente", ""] + ([f"- {title[c['id']]}: {c['draft']['reason']}" for c in failing] or ["- Nada."])
    return "\n".join(lines) + "\n"


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
