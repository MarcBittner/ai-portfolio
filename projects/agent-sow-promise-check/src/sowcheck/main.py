from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import ai, rules, samples
from .models import Deal

WEB = Path(__file__).parent / "web"
MAX_BODY = 100_000
app = FastAPI(title="SOW promise check")


@app.middleware("http")
async def limit_body(request: Request, call_next):
    length = request.headers.get("content-length", "")
    if request.method == "POST" and (not length.isdigit() or int(length) > MAX_BODY):
        return JSONResponse({"detail": "Send less than 100 KB, with a Content-Length."}, status_code=413)
    return await call_next(request)


FIELDS = {"sow": "SOW text", "fee": "Fixed fee", "team": "Team", "day_cost": "Cost per person-day",
          "margin": "Margin floor", "steps": "The step list", "volume": "cases a month (volume)",
          "minutes": "minutes each", "labelled": "labelled cases", "spike_accuracy": "prototype accuracy",
          "consequence": "a mistake is",
          "access": "system access"}


def sentence(e: dict) -> str:
    """One validation error in the words of the page. Never the input itself, which may not even serialise."""
    kind, ctx, loc = e["type"], e.get("ctx", {}), [x for x in e["loc"] if x != "body"]
    if kind == "json_invalid":
        return "The request is not valid JSON"
    where = []
    if loc[:1] == ["steps"] and len(loc) > 1:
        where, loc = [f"Step {loc[1] + 1}"], loc[2:]
    where += [FIELDS.get(str(x), str(x)) for x in loc]
    share = e["loc"][-1:] in (("spike_accuracy",), ("margin",))
    limit = next((v for k, v in ctx.items() if k in ("ge", "gt", "le", "lt", "min_length", "max_length")), None)
    if limit is not None:
        limit = f"{limit * 100:g}%" if share else f"{limit:,.0f}" if limit == int(limit) else f"{limit:g}"
    said = {"greater_than_equal": f"must be {limit} or more", "greater_than": f"must be more than {limit}",
            "less_than_equal": f"must be {limit} or less", "missing": "is missing",
            "string_too_long": f"is longer than {limit} characters", "too_long": f"has more than {limit} entries",
            "string_too_short": f"needs at least {limit} characters", "too_short": f"needs at least {limit}",
            "literal_error": f"must be {ctx.get('expected')}", "value_error": str(ctx.get("error", "is not valid")),
            "int_from_float": "must be a whole number", "finite_number": "must be a number",
            "string_pattern_mismatch": "may hold only letters, digits, - and _"}.get(
                kind, "must be a number" if kind.startswith(("float", "int")) else "is not valid")
    return f"{', '.join(where) or 'The pursuit'} {said}"


@app.exception_handler(RequestValidationError)
async def explain(_: Request, exc: RequestValidationError):
    return JSONResponse({"detail": ". ".join(sentence(e) for e in exc.errors()[:4]) + "."}, status_code=422)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/samples")
def sample_deals():
    return samples.SAMPLES


@app.post("/api/check")
def check(deal: Deal):
    return rules.check(deal)


@app.post("/api/draft")
def draft(deal: Deal):
    return ai.draft(deal)


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


app.mount("/static", StaticFiles(directory=WEB), name="static")
