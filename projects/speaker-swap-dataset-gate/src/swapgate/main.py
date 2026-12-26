"""HTTP layer. The visitor's choices travel with each request, so the server keeps none of them."""
import threading
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, File, Form, HTTPException, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as AnyHTTPException

from . import gate, intake, note, samples, wav

MAX_BODY = 6_000_000
MAX_TRANSCRIPT = 400_000
STATIC = Path(__file__).parent / "static"
Row = Annotated[str, Field(pattern=r"^S-\d{3}:\d{1,3}[ab]?$")]
Sid = Annotated[str, Field(pattern=r"^S-\d{3}$")]


class Answer(BaseModel):
    role: Literal["clinician", "participant", "someone else"]
    code: Literal["ideation", "side_effect", "change_talk", "risk_question", "reflection", "plan"] | None = None


class Plant(BaseModel):
    session: Sid
    first: int = Field(ge=1, le=200)
    last: int = Field(ge=1, le=200)


class State(BaseModel):
    decisions: dict[Sid, Literal["repair", "drop"]] = Field(default_factory=dict, max_length=20)
    settled: dict[Sid, Literal["A", "B", "labels"]] = Field(default_factory=dict, max_length=20)
    answers: dict[Row, Answer] = Field(default_factory=dict, max_length=400)
    floor: int = Field(4, ge=0, le=50)
    minutes: float = Field(0.8, ge=.1, le=30)
    plant: Plant | None = None


class BodyLimit:
    """Counts what really arrives, because a length header can be missing or wrong."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST":
            return await self.app(scope, receive, send)
        chunks, size = [], 0
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return None
            size += len(message.get("body", b""))
            if size <= MAX_BODY:
                chunks.append(message.get("body", b""))
            if not message.get("more_body"):
                break
        if size > MAX_BODY:
            text = f"That is more than {MAX_BODY // 1_000_000} MB. Send a shorter piece."
            answer = JSONResponse({"error": text}, 413)
            return await answer(scope, receive, send)
        body, sent = b"".join(chunks), False
        chunks.clear()

        async def again():
            nonlocal sent, body
            if sent:
                return await receive()
            sent = True
            whole, body = body, b""
            return {"type": "http.request", "body": whole, "more_body": False}

        return await self.app(scope, again, send)


app = FastAPI(title="Speaker swap dataset gate")
app.add_middleware(GZipMiddleware, minimum_size=2000)
app.add_middleware(BodyLimit)
_one_upload = threading.Semaphore(1)


@app.exception_handler(AnyHTTPException)
async def plain_error(request, e):
    if e.status_code == 404 and not request.url.path.startswith("/api/"):
        return HTMLResponse('<!doctype html><html lang="en"><meta name="viewport" content="width=device-width">'
                            '<title>No such page</title><p>There is no page at this address. '
                            '<a href="/">Open the speaker swap dataset gate</a></p></html>', 404)
    return JSONResponse({"error": e.detail}, e.status_code)


@app.exception_handler(RequestValidationError)
async def bad_request(_, e):
    first = e.errors()[0]
    if first["type"] == "string_too_long" and first["loc"][-1] == "transcript":
        text = f"The transcript is longer than {MAX_TRANSCRIPT:,} characters. Send a shorter piece."
        return JSONResponse({"error": text}, 422)
    where = ".".join(str(x) for x in first["loc"][1:]) or "the request"
    return JSONResponse({"error": f"{where}: {first['msg']}"}, 422)


def _transcript(session, plant):
    if not plant or plant.session != session["id"]:
        return session
    if plant.last < plant.first or plant.last > len(session["turns"]):
        raise HTTPException(422, f"{session['id']} has turns 1 to {len(session['turns'])}. "
                                 "Pick a first and a last turn in that order.")
    turns = [dict(t, speaker=gate.OTHER[t["speaker"]]) if plant.first <= i <= plant.last else t
             for i, t in enumerate(session["turns"], 1)]
    return dict(session, turns=turns)


def _pairs(state):
    if state.plant and state.plant.session not in samples.BY_ID:
        raise HTTPException(422, f"There is no session {state.plant.session}.")
    out = []
    for s in samples.SESSIONS:
        shown = _transcript(s, state.plant)
        out.append((shown, gate.assess(shown, samples.heard(s["id"])["voices"], state.settled.get(s["id"]))))
    return out


def _view(session, found, length, minutes):
    turns = []
    for i, (t, f, w) in enumerate(zip(session["turns"], found["turns"], found["voices"]["turns"], strict=True), 1):
        turns.append(dict(n=i, start=t["start"], end=t["end"], speaker=t["speaker"], text=t["text"], code=t["code"],
                          finding=f["finding"], role=f["role"], taken=bool(f.get("taken")), voice=w["voice"],
                          margin=w["margin"], hz=w["hz"],
                          why=w["why"], split=w["split"], speech=w["speech"]))
    v = found["voices"]
    return dict(id=session["id"], kind=session["kind"], split=session["split"], participant=session["participant"],
                clinician=session["clinician"], length=round(length, 2), problems=found["problems"],
                separation=v["separation"], enough=gate.MIN_SEPARATION, hz=v["hz"], words_say=found["words_say"],
                clinician_voice=found["clinician_voice"], settled=found["settled"], turns=turns,
                ways=gate.ways_out(session, found, minutes))


def _cut(pairs, state):
    try:
        return gate.cut(pairs, state.model_dump())
    except gate.Refused as e:
        raise HTTPException(422, str(e)) from e


def _key(session, queued):
    """The sample's own right answer. An uploaded recording has none."""
    t = session["turns"][queued["turn"]]
    if t["truth"] == "both":
        return dict(role=t["truth_parts"][queued["row"].endswith("b")], code=None)
    return dict(role=t["truth"], code=t["truth_code"] if t["truth"] != "someone else" else None)


def _planted(pairs, plant):
    """Counts the check's answer against the truth of the sample, which the check itself never sees."""
    if not plant:
        return None
    session, found = next(p for p in pairs if p[0]["id"] == plant.session)
    rows = list(zip(session["turns"], found["turns"], strict=True))
    wrong = [f["finding"] for t, f in rows if t["truth"] in gate.ROLES and t["truth"] != t["speaker"]]
    short = sum(bool(f.get("taken")) for t, f in rows if t["truth"] in gate.ROLES and t["truth"] != t["speaker"])
    right = [f["finding"] for t, f in rows if t["truth"] == t["speaker"]]
    return dict(session=session["id"], first=plant.first, last=plant.last, wrong=len(wrong),
                found=wrong.count("swapped"), asked=len(wrong) - wrong.count("swapped") - wrong.count("agrees"),
                missed=wrong.count("agrees"), short=short, false=right.count("swapped"), problems=found["problems"])


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/{name}.{kind}")
def asset(name: str, kind: str):
    path = STATIC / f"{name}.{kind}"
    if f"{name}.{kind}" not in ("app.js", "style.css"):
        raise HTTPException(404, "There is no such file.")
    return FileResponse(path, headers={"Cache-Control": "no-cache"})


@app.get("/api/recording/{sid}")
def recording(sid: str):
    if sid not in samples.BY_ID:
        raise HTTPException(404, f"There is no recording {sid[:20]}.")
    return Response(wav.pcm16(samples.recording(sid)), media_type="audio/wav",
                    headers={"Cache-Control": "private, no-store"})


@app.post("/api/evaluate")
def evaluate(state: State):
    pairs = _pairs(state)
    sound = {s["id"]: dict(length=samples.heard(s["id"])["length"], speech=[w["speech"] for w in f["voices"]["turns"]])
             for s, f in pairs}
    out = _cut(pairs, state)
    by_id = {s["id"]: s for s, _ in pairs}
    return dict(
        sessions=[_view(s, f, sound[s["id"]]["length"], state.minutes) for s, f in pairs],
        checks=intake.usual_checks([s for s, _ in pairs], sound), codes={c: v for c, v in gate.CODES.items()},
        asks={k: v[0] for k, v in gate.ASK.items()}, blockers=out["blockers"], table=out["table"], diff=out["diff"],
        queue=[dict(q, key=_key(by_id[q["session"]], q)) for q in out["queue"]],
        states={r["row"]: dict(state=r["state"], speaker=r["speaker"], code=r["code"], judged=r["judged"],
                               reason=r["reason"], text=r["text"]) for r in out["rows"]},
        planted=_planted(pairs, state.plant))


@app.post("/api/cut")
def make_version(state: State):
    out = _cut(_pairs(state), state)
    if out["blockers"]:
        return JSONResponse({"error": out["blockers"][0]["text"], "blockers": out["blockers"]}, 409)
    return dict(version=out["version"], diff=out["diff"], table=out["table"])


@app.post("/api/note")
def data_note(state: State):
    out = _cut(_pairs(state), state)
    if out["blockers"]:
        return JSONResponse({"error": out["blockers"][0]["text"], "blockers": out["blockers"]}, 409)
    return note.write(out)


@app.post("/api/check")
def check_own(transcript: Annotated[str, Form(max_length=MAX_TRANSCRIPT)],
              recording: Annotated[UploadFile | None, File()] = None,
              sample: Annotated[str, Form()] = "", settled: Annotated[Literal["", "A", "B", "labels"], Form()] = "",
              minutes: Annotated[float, Form(ge=.1, le=30)] = .8):
    if not _one_upload.acquire(timeout=20):
        raise HTTPException(429, "Several recordings are being checked right now. Try again in a moment.")
    try:
        sent = recording.file.read() if recording is not None else b""
        if not sent and sample not in samples.BY_ID:
            raise HTTPException(422, "Choose a WAV file, or one of the sample recordings.")
        wave = wav.read(sent) if sent else samples.recording(sample)
        length = len(wave) / wav.RATE
        turns, said = intake.parse(transcript, length)
        voices = samples.listen(wave, turns)
    except (wav.BadAudio, intake.BadTranscript) as e:
        raise HTTPException(422, str(e)) from e
    finally:
        _one_upload.release()
    session = dict(id="Yours", kind="Your recording", split="none", participant="unknown", clinician="unknown",
                   turns=turns)
    found = gate.assess(session, voices, settled or None)
    rows, _ = gate.rework(session, found, "repair", {})
    corrected = [dict(start=round(r["start"], 2), end=round(r["end"], 2), speaker=r["speaker"], text=r["text"],
                      code=r["code"], state=r["state"], reason=r["reason"]) for r in rows]
    return dict(session=_view(session, found, length, minutes), said=said, corrected=corrected)
