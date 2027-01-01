"""Two read-only routes and a health check. Nothing is stored, so visitors cannot affect each other."""

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, PlainTextResponse

from . import gateway, page, review

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


def design_of(request: Request):
    return tuple(request.query_params.get(part) == "1" for part in gateway.PARTS)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    if request.query_params.get("review") != "1":
        return page.render((True, True, True))
    design = design_of(request)
    return page.render(design, review.run(design))


@app.get("/decision.md")
def decision(request: Request):
    return PlainTextResponse(
        page.markdown(review.run(design_of(request))),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="decision-record.md"'},
    )
