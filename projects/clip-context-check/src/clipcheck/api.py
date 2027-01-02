"""The web service. It keeps nothing of a visitor: every call carries the cut it asks about."""

import html
import json
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, Response

from .captions import check_caption
from .count import run_count
from .decide import judge
from .posts import why_line
from .store import LINKS, REFUSED, answer
from .talks import TALKS, clock

BODY_LIMIT = 2048
PAGE = (Path(__file__).parent / "static" / "index.html").read_text()
PICKS = answer("picks")["clips"]
CAPTIONS = answer("captions")["clips"]
SHOWN = "long"


class Limiter:
    """Calls per address in a sliding minute, held in memory."""

    def __init__(self, limit: int = 240, window: float = 60.0):
        self.limit, self.window = limit, window
        self.calls: dict[str, list[float]] = {}

    def reset(self) -> None:
        self.calls.clear()

    def allow(self, who: str) -> bool:
        now = time.monotonic()
        if len(self.calls) > 5000:
            self.calls.clear()
        recent = [t for t in self.calls.get(who, []) if now - t < self.window]
        self.calls[who] = recent
        if len(recent) >= self.limit:
            return False
        recent.append(now)
        return True


limiter = Limiter()
app = FastAPI(title="Clip context check")


@app.exception_handler(RequestValidationError)
async def wrong_address(request: Request, error: RequestValidationError):
    return JSONResponse({"detail": "Give “talk” and the sentence numbers “start” and “end”."}, 422)


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.url.path != "/health":
        forwarded = request.headers.get("x-forwarded-for", "").split(",")[-1].strip()
        if not limiter.allow(forwarded or (request.client.host if request.client else "unknown")):
            return JSONResponse({"detail": "Too many calls in one minute. Wait a moment and try again."}, 429)
    return await call_next(request)


async def _body(request: Request) -> bytes:
    data = b""
    async for chunk in request.stream():
        data += chunk
        if len(data) > BODY_LIMIT:
            raise HTTPException(413, f"The request is larger than {BODY_LIMIT} bytes.")
    return data


def _cut(talk, start, end):
    if not isinstance(talk, str) or talk not in TALKS:
        raise HTTPException(422, f"Unknown talk. Use one of: {', '.join(TALKS)}.")
    known = TALKS[talk]
    for name, value in (("start", start), ("end", end)):
        if type(value) is not int:
            raise HTTPException(422, f"“{name}” must be a sentence number.")
        if not known.has(value):
            raise HTTPException(422, f"There is no sentence {value}; this talk has 1 to {len(known.sentences)}.")
    if end < start:
        raise HTTPException(422, "The cut ends before it starts.")
    return known


def _captions(clip: int, result: dict) -> list[dict]:
    names = {"instagram": "Instagram", "tiktok": "TikTok", "youtube": "YouTube", "x": "X", "linkedin": "LinkedIn"}
    return [{"platform": key, "name": name, "text": CAPTIONS[clip - 1][key],
             **check_caption(key, CAPTIONS[clip - 1][key], result["text"], result["seconds"])}
            for key, name in names.items()]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def page():
    first = PICKS[0]
    return PAGE.replace("__FIRST__", html.escape(TALKS[SHOWN].text(first["start"], first["end"])))


@app.post("/api/run")
def run():
    talk = TALKS[SHOWN]
    cards = []
    for number, pick in enumerate(PICKS, 1):
        result = judge(talk, LINKS[SHOWN], pick["start"], pick["end"])
        cards.append({**result, "clip": number, "key": pick["key"], "why_line": why_line(pick["opens_with"]),
                      "captions": _captions(number, result)})
    sentences = [{**s, "at": clock(s["start"])} for s in talk.sentences]
    return {"talk": talk.id, "title": talk.title, "cards": cards, "sentences": sentences,
            "links": len(LINKS[SHOWN]), "refused": len(REFUSED[SHOWN]), "count": run_count()}


@app.post("/api/check")
async def check(request: Request):
    try:
        asked = json.loads(await _body(request))
        talk, start, end = asked["talk"], asked["start"], asked["end"]
        clip = asked.get("clip")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(422, "Send JSON with “talk”, “start” and “end”.") from None
    result = judge(_cut(talk, start, end), LINKS[talk], start, end)
    if clip is not None:
        if talk != SHOWN or type(clip) is not int or not 1 <= clip <= len(PICKS):
            raise HTTPException(422, f"“clip” is a number from 1 to {len(PICKS)}, for the talk “{SHOWN}”.")
        result["captions"] = _captions(clip, result)
    return result


def _passed(talk: str, start: int, end: int):
    known = _cut(talk, start, end)
    result = judge(known, LINKS[talk], start, end)
    if result["status"] == "held":
        first = result["missing"][0]
        raise HTTPException(409, f"Held, so no download. {first['reason']} At {first['at']}: “{first['text']}”")
    if result["status"] == "person":
        raise HTTPException(409, f"Waits for a person, so no download. {result['promises'][0]['rule']}")
    return known, result


def _stamp(seconds: float) -> str:
    ms = round(seconds * 1000)
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02}.{ms % 1000:03}"


@app.get("/api/download/captions.vtt")
def captions_file(talk: str, start: int, end: int):
    known, _ = _passed(talk, start, end)
    zero = known.sentence(start)["start"]
    cues = ["WEBVTT"]
    for sentence in known.sentences[start - 1:end]:
        words = [html.escape(w, quote=False) if i == 0 else f"<{_stamp(a - zero)}>{html.escape(w, quote=False)}"
                 for i, (w, a, _) in enumerate(sentence["words"])]
        cues.append(f"{_stamp(sentence['start'] - zero)} --> {_stamp(sentence['end'] - zero)}\n{' '.join(words)}")
    return PlainTextResponse("\n\n".join(cues) + "\n", media_type="text/vtt; charset=utf-8",
                             headers={"Content-Disposition": f'attachment; filename="clip-{start}-{end}.vtt"'})


@app.get("/api/download/cut.json")
def cut_list(talk: str, start: int, end: int):
    known, result = _passed(talk, start, end)
    body = {"talk": talk, "first_sentence": start, "last_sentence": end,
            "start_seconds": known.sentence(start)["start"], "end_seconds": known.sentence(end)["end"],
            "seconds": result["seconds"], "checked": "nothing found in the talk that changes it"}
    return Response(json.dumps(body, indent=2), media_type="application/json",
                    headers={"Content-Disposition": f'attachment; filename="cut-{start}-{end}.json"'})
