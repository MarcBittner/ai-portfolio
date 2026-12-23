import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import engine, events, gate

ROOT = Path(os.environ.get("APP_ROOT") or Path(__file__).resolve().parents[2])
app = FastAPI(title="Detection quality gate")

# Scores order the gaps: 3 x actively exploited + 2 x customers asking + field data already parsed.
BACKLOG = [
    {"technique": "T1059.001", "name": "PowerShell", "exploited": 1, "asks": 4},
    {"technique": "T1110.003", "name": "Password spraying", "exploited": 1, "asks": 5},
    {"technique": "T1098.001", "name": "Additional cloud credentials", "exploited": 1, "asks": 2},
    {"technique": "T1003.001", "name": "LSASS memory", "exploited": 1, "asks": 3},
    {"technique": "T1552.001", "name": "Credentials in files (AI agent)", "exploited": 0, "asks": 3},
    {"technique": "T1486", "name": "Data encrypted for impact", "exploited": 1, "asks": 4},
    {"technique": "T1048", "name": "Exfiltration over another protocol", "exploited": 0, "asks": 2},
    {"technique": "T1566.001", "name": "Spearphishing attachment", "exploited": 1, "asks": 1},
]
PARSED = {"T1059.001", "T1110.003", "T1098.001", "T1003.001", "T1552.001", "T1048"}


def _files() -> list[tuple[str, str, str]]:
    return [(path.stem, source, path.read_text())
            for source in ("review", "detections", "imported")
            for path in sorted((ROOT / "content" / source).glob("*.yml"))]


class Submission(BaseModel):
    rule: str = Field(max_length=engine.MAX_RULE_CHARS)
    drift: bool = False


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/content")
def content(drift: bool = False):
    rules, covered = [], {}
    for name, source, text in _files():
        report = gate.evaluate(text, drift)
        rules.append({"name": name, "source": source, "text": text,
                      **{k: report[k] for k in ("title", "type", "ships", "attack_alerts", "false_positives")}})
        if source == "detections" and report["ships"]:
            covered.update({t: report["title"] for t in report["techniques"]})
    backlog = [{**item, "parsed": item["technique"] in PARSED, "covered_by": covered.get(item["technique"]),
                "score": 3 * item["exploited"] + 2 * item["asks"] + (item["technique"] in PARSED)}
               for item in BACKLOG]
    backlog.sort(key=lambda i: (i["covered_by"] is not None, -i["score"]))
    day, _ = events.replay_day()
    return {"rules": rules, "backlog": backlog, "events_today": len(day)}


@app.post("/api/evaluate")
def evaluate(submission: Submission):
    try:
        return gate.evaluate(submission.rule, submission.drift)
    except engine.RuleError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/api/events")
def today():
    return events.replay_day()[0]


@app.get("/")
def index():
    return FileResponse(ROOT / "web" / "index.html")
