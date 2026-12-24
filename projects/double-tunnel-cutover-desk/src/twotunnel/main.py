from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import commands, plan, report, rules, sample
from .model import InputError
from .parse import VENDORS
from .tunnels import BOXES, Lab, approved

app = FastAPI(title="Double tunnel cutover desk", docs_url=None, redoc_url=None, openapi_url=None)
MAX_BODY = 1_000_000
BoxName = Literal["A-outer", "A-inner", "B-inner", "B-outer"]


class Box(BaseModel):
    config: str = Field(max_length=100_000)
    pem: str = Field(default="", max_length=60_000)


class Limits(BaseModel):
    ike_hours: int = Field(24, ge=1, le=168)
    esp_hours: int = Field(8, ge=1, le=168)
    crl_days: int = Field(31, ge=1, le=366)
    black_mtu: int = Field(1500, ge=576, le=9216)
    nat: bool = False


class Solution(BaseModel):
    """Everything travels with each request. The server keeps none of it."""
    as_of: str = Field(max_length=10)
    seat: Literal["A", "B"] = "A"
    sites: tuple[str, str] = ("Site A", "Site B")
    limits: Limits = Field(default_factory=Limits)
    crl_servers: str = Field(default="", max_length=5_000)
    crls: str = Field(default="", max_length=200_000)
    boxes: dict[BoxName, Box] = Field(min_length=4)

    def data(self) -> dict:
        d = self.model_dump()
        d["sites"] = [x[:40] for x in self.sites]
        return d


class Order(BaseModel):
    solution: Solution
    order: list[str] = Field(max_length=100)


class Typed(BaseModel):
    solution: Solution
    box: BoxName
    commands: str = Field(max_length=10_000)


FIELDS = {"ike_hours": "IKE key lifetime", "esp_hours": "ESP key lifetime", "crl_days": "CRL validity",
          "black_mtu": "MTU of the Black network"}


@app.exception_handler(InputError)
def input_error(_: Request, e: InputError) -> JSONResponse:
    return JSONResponse({"detail": str(e)}, status_code=422)


@app.exception_handler(RequestValidationError)
def field_error(_: Request, e: RequestValidationError) -> JSONResponse:
    # The default answer repeats the input, which may be a whole configuration.
    first = e.errors()[0]
    where = " ".join(str(x) for x in first["loc"] if x not in ("body", "solution"))
    if first["loc"][-1] in FIELDS:
        where = f"{FIELDS[first['loc'][-1]]} ({first['loc'][-1]})"
    return JSONResponse({"detail": f"{where}: {first['msg']}"}, status_code=422)


@app.middleware("http")
async def limits_and_headers(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"detail": "The request must state its length"}, status_code=411)
        if int(size) > MAX_BODY:
            return JSONResponse({"detail": "The files are larger than 1 MB together"}, status_code=413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "private, no-store" if request.url.path.startswith("/api") else "no-cache"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:"
    return response


def describe(s: dict) -> dict:
    lab = Lab(s)
    up = lab.running()
    end = lab.soonest_end()
    cold = {}
    for site in "AB":
        state, events = lab.cold(site)
        cold[site] = {"tunnels": state, "events": events}
    return {
        "tunnels": {t: {"up": up[t], "ike": link.ike, "esp": [" / ".join(filter(None, e)).upper() for e in link.esp],
                        "faults": link.faults,
                        "approved": bool(link.ike) and approved(link.ike[0])} for t, link in lab.links.items()},
        "boxes": {k: {"host": lab.name(k), "vendor": VENDORS[lab.boxes[k].vendor]} for k in BOXES},
        "rules": rules.check(lab), "cold": cold, "ends": end.isoformat() if end else None,
    }


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample() -> dict:
    return sample.build()


@app.post("/api/check")
def post_check(s: Solution) -> dict:
    return describe(s.data())


@app.post("/api/plan")
def post_plan(s: Solution) -> dict:
    p = plan.build(s.data())
    # The browser needs the names and orders. The commands come with each simulated step.
    return {k: p[k] for k in ("manual", "left_out", "orders")}


@app.post("/api/walk")
def post_walk(o: Order) -> dict:
    out = plan.walk(o.solution.data(), o.order)
    return {"steps": out["steps"], "not_reached": out["not_reached"], "boxes": out["result"]["boxes"]}


@app.post("/api/commands")
def post_commands(t: Typed) -> dict:
    s = t.solution.data()
    before = Lab(s)
    up, cache = before.running_state()
    s["boxes"][t.box]["config"] = commands.run(s["boxes"][t.box]["config"], t.commands)
    after = Lab(s)
    now, _ = after.settle(up, cache)
    return {"config": s["boxes"][t.box]["config"], "tunnels": after.as_dict(now),
            "dropped": {x: after.links[x].faults for x in after.links if x in up - now}}


@app.post("/api/report")
def post_report(o: Order) -> Response:
    pdf = report.build(o.solution.data(), o.order)
    return Response(pdf, media_type="application/pdf",
                    headers={"Content-Disposition": 'attachment; filename="test-report.pdf"'})


app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True))
