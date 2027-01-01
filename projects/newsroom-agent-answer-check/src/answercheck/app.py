"""The page, the check behind its one button and the two files it hands out."""

import csv
import io
import os
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Response
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from . import agent, checker, data, editor

STATIC = Path(__file__).resolve().parent / "static"
NEWSROOMS, PER_NEWSROOM = 220, 300
GENERATIVE, TENANT, ACTION, ACTIONS_PER_ANSWER = 2, 10, 5, 0

app = FastAPI(title="Newsroom agent answer check", docs_url=None, redoc_url=None, openapi_url=None)

Fix = Literal["only_sources", "corrected", "folder"]


class Check(BaseModel):
    model_config = ConfigDict(extra="forbid")
    fixes: list[Fix] = Field(default_factory=list, max_length=3)


def cost(fixes):
    tenant = 0 if "folder" in fixes else TENANT
    per = GENERATIVE + tenant + ACTION * ACTIONS_PER_ANSWER
    return {"per_question": per, "generative": GENERATIVE, "grounding": tenant, "actions": ACTIONS_PER_ANSWER,
            "action_rate": ACTION, "newsrooms": NEWSROOMS, "questions_per_newsroom": PER_NEWSROOM,
            "month": NEWSROOMS * PER_NEWSROOM * per}


def trust():
    """How often the checker agrees with the marks made before it was written, over both marked versions."""
    docs, marks, out = data.docs(), data.marks(), []
    counts = {"sentences": 0, "agreed": 0, "let_through": 0, "good_stopped": 0, "good_to_editor": 0,
              "marked_unsure": 0, "marked_not": 0}
    for key, marked in marks.items():
        fixes = agent.all_keys()[key]
        scope = {i: d for i, d in docs.items() if d["folder"] in agent.folders(fixes)}
        for answer in data.answers(key):
            for i, sentence in enumerate(answer["sentences"]):
                mark = marked[f"{answer['n']}.{i}"]
                said = checker.check_sentence(sentence, scope)["verdict"]
                said = "backed" if said == "silent" else said
                counts["sentences"] += 1
                counts["marked_unsure"] += mark == "unsure"
                counts["marked_not"] += mark == "not"
                counts["agreed"] += said == mark
                counts["let_through"] += mark == "not" and said == "backed"
                counts["good_stopped"] += mark == "backed" and said == "not"
                counts["good_to_editor"] += mark == "backed" and said == "unsure"
                if said != mark:
                    out.append({"version": key, "question": answer["n"], "text": sentence["text"],
                                "mark": mark, "checker": said})
    return {**counts, "differences": out}


def _decision(result):
    bad, wrong, unsure = result["bad_answers"], result["refused_wrongly"], result["unsure_sentences"]
    if bad:
        say = "says" if bad == 1 else "say"
        return f"Not yet: {bad} of 60 answers {say} something the cited source does not."
    if wrong:
        say = "says" if wrong == 1 else "say"
        return f"Not yet: {wrong} of 60 answers {say} nothing although the archive has it."
    if unsure:
        return f"Not yet: an editor has to settle {unsure} sentence{'s' if unsure > 1 else ''} first."
    return "Yes: each of the 60 answers is backed by a source or rightly says there is none."


def _worst(rows):
    return max(rows, key=lambda r: (r["weight"], r["bad"], r["refused_wrongly"], r["unsure"], len(r["sentences"]),
                                    bool(r["trap"]), -r["n"]))


@app.post("/api/check")
def run_check(body: Check):
    key = agent.key(body.fixes)
    docs = {i: d for i, d in data.docs().items() if d["folder"] in agent.folders(body.fixes)}
    result = checker.check_answers(data.answers(key), data.questions(), docs)
    worst = _worst(result["rows"])
    for s in worst["sentences"]:
        if worst["refused_wrongly"]:
            s.update(verdict="refused", source=worst["holds"], why="The archive does have this. See the article.")
        doc = docs.get(s["source"])
        s["doc"] = {k: doc[k] for k in ("title", "date", "kind", "folder", "text")} if doc else None
        if s["verdict"] in ("not", "unsure"):
            asked = editor.question(s["text"], s["why"])
            s["ask"], s["asked_by"] = asked["text"], asked["by"]
    flagged = [{"n": r["n"], "question": r["question"], "text": s["text"], "verdict": s["verdict"], "why": s["why"]}
               for r in result["rows"] for s in r["sentences"] if s["verdict"] in ("not", "unsure")]
    silent = [{"n": r["n"], "question": r["question"], "expected": r["expected"]}
              for r in result["rows"] if r["refused_wrongly"]]
    return {**{k: v for k, v in result.items() if k != "rows"}, "decision": _decision(result), "worst": worst,
            "flagged": flagged, "silent": silent, "editor": editor.EDITOR, "cost": cost(body.fixes),
            "trust": trust(), "manifest": agent.manifest(body.fixes)}


@app.get("/api/setup")
def setup():
    base = agent.instructions([]).split("\n")
    fixes = []
    for name, label in agent.FIXES.items():
        new = agent.instructions([name]).split("\n")
        added = [line for line in new if line not in base]
        removed = [line for line in base if line not in new]
        if name == "folder":
            added, removed = [f'"items_by_url": [{{"url": "{agent.FOLDER_URL}"}}]'], ["no folder named: searches everything"]
        fixes.append({"id": name, "label": label, "added": added, "removed": removed})
    docs = data.docs().values()
    return {"manifest": agent.manifest([]), "fixes": fixes, "questions": data.questions(),
            "newsroom_docs": sum(d["folder"] == "newsroom" for d in docs),
            "shared_docs": sum(d["folder"] == "shared" for d in docs)}


@app.get("/api/testset.csv")
def testset():
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["Question", "Expected response"])
    writer.writerows([q["question"], q["expected"]] for q in data.questions())
    return Response(out.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="ask-the-lantern-test-set.csv"'})


@app.get("/health")
def health():
    return JSONResponse({"status": "ok"})


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


def main():
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")), access_log=False)
