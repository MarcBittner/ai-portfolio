import json
import os

import uvicorn
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse

from defpick import board, model, report

STATIC = model.DATA.parent / "static"
app = FastAPI(title="AI attack defense picker", docs_url=None, redoc_url=None, openapi_url=None)


def run(quarter: str, first: str) -> dict:
    if quarter not in model.QUARTERS:
        raise HTTPException(422, "There is no such quarter.")
    if first and first not in report.engine(quarter).names:
        raise HTTPException(422, "There is no such item.")
    return report.run(quarter, first or None)


def blocks(quarter: str) -> dict:
    """The lines of the data file that each item rests on, as written."""
    out: dict = {}
    names = ("plan.yaml",) if quarter == "1" else ("plan.yaml", "second.yaml")
    for name in names:
        section = (model.DATA / name).read_text().split("\nitems:\n", 1)[1]
        for block in section.split("\n  - id: "):
            block = block.removeprefix("  - id: ").rstrip()
            key = block.split("\n", 1)[0]
            note = "\n\nChanged for this quarter:\n" if key in out else ""
            out[key] = out.get(key, "") + note + "  - id: " + block
    return out


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/run")
def api_run(quarter: str = Query("1", max_length=2), first: str = Query("", max_length=40)):
    result = run(quarter, first)
    data = report.engine(quarter).data
    return {
        **result,
        "lines": blocks(quarter),
        "tools": list(data["tools"].values()),
        "count": json.loads((model.DATA / "count.json").read_text()),
    }


@app.get("/board", response_class=HTMLResponse)
def board_page(quarter: str = Query("1", max_length=2), first: str = Query("", max_length=40)):
    return board.page(run(quarter, first))


@app.get("/data.yaml", response_class=PlainTextResponse)
def data_file(quarter: str = Query("1", max_length=2)):
    if quarter not in model.QUARTERS:
        raise HTTPException(422, "There is no such quarter.")
    name = model.QUARTERS[quarter]
    return PlainTextResponse((model.DATA / name).read_text(),
                             headers={"Content-Disposition": f'attachment; filename="{name}"'})


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


def main():
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT") or 8080))


if __name__ == "__main__":
    main()
