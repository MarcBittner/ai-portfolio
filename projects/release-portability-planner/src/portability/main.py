"""HTTP layer. Nothing is stored: the browser sends release, sites and approvals each time."""
import json
from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from .ai import propose
from .checks import check
from .guard import judge
from .load import MAX_TEXT, BadInput, load_release, load_sites
from .overlays import bundle, files, slug
from .plan import DAYS, WORK, plan, with_approved

HERE = Path(__file__).parent
MAX_BODY = 1_000_000

app = FastAPI(title="Release portability planner", docs_url=None, redoc_url=None)


class Approval(BaseModel):
    site: str = Field(max_length=60)
    finding: str = Field(max_length=600)
    patches: list = Field(max_length=10)
    by: str = Field("", max_length=80)


class Ask(BaseModel):
    release: str = Field(max_length=MAX_TEXT)
    sites: str = Field(max_length=MAX_TEXT)
    days: float = Field(ge=0, le=1000, allow_inf_nan=False)
    costs: dict[str, float] = {}
    approvals: list[Approval] = Field([], max_length=60)

    @field_validator("costs")
    @classmethod
    def known(cls, v):
        if set(v) - set(WORK):
            raise ValueError("names work that is not known")
        if any(not 0 <= d <= 1000 for d in v.values()):
            raise ValueError("needs days from 0 to 1000")
        return v


class OneSite(Ask):
    site: str


class One(OneSite):
    finding: str
    patches: object = None


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"errors": ["The request has no length."]}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"errors": ["The text is too long. Paste at most 300 KB."]}, 413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "private, no-store" if request.url.path.startswith("/api") else "no-cache"
    return response


@app.exception_handler(BadInput)
async def bad_input(_, exc: BadInput):
    return JSONResponse({"errors": [str(exc)]}, 422)


@app.exception_handler(RequestValidationError)
async def bad_request(_, exc: RequestValidationError):
    return JSONResponse({"errors": [f"{' '.join(map(str, e['loc'][1:])) or 'The request'}: "
                                    f"{e['msg'].removeprefix('Value error, ')}." for e in exc.errors()[:6]]}, 422)


def run(ask: Ask) -> dict:
    return plan(load_release(ask.release), load_sites(ask.sites), ask.days, DAYS | ask.costs,
                [a.model_dump() for a in ask.approvals])


def public(got: dict) -> dict:
    return {**got, "sites": [{k: v for k, v in s.items() if not k.startswith("_")} for s in got["sites"]]}


def one(ask: One):
    docs = load_release(ask.release)
    site = next((s for s in load_sites(ask.sites) if s.name == ask.site), None)
    if site:
        # The patches run one after the other, so a new one is written and judged on top of the approved ones.
        others = [a.model_dump() for a in ask.approvals if a.finding != ask.finding]
        docs, _ = with_approved(docs, site, others, [])
    found = next((f for f in check(docs, site) if f.key == ask.finding), None) if site else None
    if not found:
        raise BadInput("This problem is no longer in the release. Reload the plan.")
    return docs, site, found


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/sample")
def sample():
    return {"release": (HERE / "sample/release.yaml").read_text(), "sites": (HERE / "sample/sites.yaml").read_text(),
            "days": 10, "costs": DAYS, "approvals": []}


@app.post("/api/plan")
def post_plan(ask: Ask):
    return public(run(ask))


@app.post("/api/propose")
def post_propose(ask: One):
    return propose(*one(ask))


@app.post("/api/judge")
def post_judge(ask: One):
    return judge(*one(ask), ask.patches)


@app.post("/api/overlays")
def post_overlays(ask: Ask):
    got = run(ask)
    stamp = datetime.now(UTC).isoformat(timespec="seconds")
    parts = files(ask.release, got, stamp)
    if not any(p.startswith("sites/") for p in parts):
        return JSONResponse({"errors": ["No site opens with these days, so there is no overlay."]}, 409)
    return Response(bundle(parts), media_type="application/zip",
                    headers={"X-Files": json.dumps(sorted(parts))})


@app.post("/api/overlay-text")
def post_overlay_text(ask: OneSite):
    got = run(ask)
    parts = files(ask.release, got, "")
    text = parts.get(f"sites/{slug(ask.site)}/kustomization.yaml")
    if text is None:
        return JSONResponse({"errors": [f"{ask.site} does not open with these days, so it has no overlay yet."]}, 409)
    return {"path": f"sites/{slug(ask.site)}/kustomization.yaml", "text": text}


@app.get("/")
def index():
    return FileResponse(HERE / "web/index.html")


app.mount("/", StaticFiles(directory=HERE / "web"))
