import html
import json
import re
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles

from pagesorter import requests, run

ROOT = Path(__file__).parent.parent.parent
WEB = ROOT / "web"
MODE = Query("pages", pattern="^(every|documents|pages|free)$")

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/run")
def sort_pages(mode: str = MODE):
    result, alone = run.run(mode), run.run("free")
    papers = run.load("pages")
    for page, free in zip(result["pages"], alone["pages"], strict=True):
        page["plain"] = papers[page["doc"]][page["page"] - 1]["text"]
        page["plain_facts"] = free["facts"]
    result["free_only"] = {k: alone[k] for k in ("missing", "wrong", "person", "facts", "missed_ai")}
    return result


@app.get("/api/requests")
def download(mode: str = MODE):
    if mode == "free":
        raise HTTPException(422, "The free reader alone is a comparison, not a way to load.")
    return Response(
        json.dumps(requests.build(mode), indent=2),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="data-sources-{mode}.json"'},
    )


STYLE = (
    "body{margin:0 auto;max-width:760px;padding:14px;font:15px/1.5 system-ui,sans-serif;color:#16242b}"
    "h1{font-size:22px;line-height:1.2}h2{font-size:17px}table{border-collapse:collapse;font-size:12.5px}"
    "td,th{border:1px solid #d8e0e3;padding:3px 5px;text-align:left}"
)


def as_html(paper):
    """Only what the decision paper uses: headings, paragraphs, bullet lists and one kind of table."""
    parts = []
    for block in paper.strip().split("\n\n"):
        lines = html.escape(block, quote=False).split("\n")
        while lines and lines[0].startswith("#"):
            marks, _, text = lines.pop(0).partition(" ")
            parts.append(f"<h{len(marks)}>{text}</h{len(marks)}>")
        if not lines:
            continue
        if lines[0].startswith("|"):
            rows = [line.strip("|").split("|") for line in lines if not re.fullmatch(r"[|\- :]+", line)]
            cells = ["".join(f"<td>{c.strip()}</td>" for c in row) for row in rows]
            parts.append("<table>" + "".join(f"<tr>{c}</tr>" for c in cells) + "</table>")
        elif lines[0].startswith("- "):
            items = " ".join("\n" + line[2:] if line.startswith("- ") else line.strip() for line in lines)
            parts.append("<ul>" + "".join(f"<li>{i.strip()}</li>" for i in items.split("\n") if i) + "</ul>")
        else:
            parts.append(f"<p>{' '.join(lines)}</p>")
    return "".join(parts)


@app.get("/decision")
def decision():
    return HTMLResponse(
        '<!doctype html><html lang="en"><meta charset="utf-8"><title>The decision, one page</title>'
        f'<meta name="viewport" content="width=device-width, initial-scale=1"><style>{STYLE}</style>'
        + as_html((ROOT / "docs" / "adr-0001.md").read_text())
    )


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


app.mount("/tiles", StaticFiles(directory=WEB / "tiles"), name="tiles")
