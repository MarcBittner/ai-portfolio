from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse, PlainTextResponse

from . import acl, check
from .company import CHANGES, load

HERE = Path(__file__).resolve().parent
TERRAFORM = HERE.parents[1] / "terraform" / "main.tf"
Change = Literal["move", "unshare"]

app = FastAPI(title="Moved staff search check")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/company")
def company_overview():
    company = load()
    first = acl.first_index(company)
    return {
        "changes": CHANGES,
        "people": [{"name": p["name"], "team": p["team"]} for p in company.people.values()],
        "files": [
            {
                "title": d["title"],
                "team": d["team"],
                "readers": [p["name"] for key, p in company.people.items() if acl.may_read(first[i], key)],
            }
            for i, d in company.documents.items()
        ],
    }


@app.get("/api/check")
def run_check(change: Change = "move", updated: bool = False):
    return check.report(load(), change, updated)


@app.get("/api/import-file", response_class=PlainTextResponse)
def import_file(change: Change = "move"):
    company = load()
    return "\n".join(acl.import_lines(company, acl.first_index(company), company.truth(change))) + "\n"


@app.get("/api/terraform", response_class=PlainTextResponse)
def terraform():
    return TERRAFORM.read_text()


def _page(name):
    def serve():
        return FileResponse(HERE / "web" / name, headers={"Cache-Control": "no-cache"})

    return serve


for route, name in {"/": "index.html", "/app.js": "app.js", "/style.css": "style.css"}.items():
    app.get(route, include_in_schema=False)(_page(name))
