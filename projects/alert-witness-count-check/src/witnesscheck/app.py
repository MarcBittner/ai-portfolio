"""One page. The server keeps no state: a run is worked out from its alert and its fault each time."""

import json
import re
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, Response

from . import faults, score
from .check import line_name
from .lines import false_id, load_alerts, load_truth, writer
from .models import AGENTS

app = FastAPI(title="Alert witness count check", docs_url=None, redoc_url=None)
PAGE = Path(__file__).with_name("page.html")
START = "a02"

HEADINGS = {"signins": "Who signed in", "programs": "What ran", "connections": "What left the building"}
VERDICTS = {"break-in": "Break-in", "harmless": "Harmless", "person": "A person must look"}
SHOWN = ("EventID", "TimeCreated", "UtcTime", "ts", "Computer", "TargetUserName", "User", "LogonType",
         "IpAddress", "WorkstationName", "Image", "CommandLine", "ParentImage", "SourceIp", "DestinationIp",
         "DestinationPort", "id.orig_h", "id.resp_h", "id.resp_p", "service", "orig_bytes", "resp_bytes")


def labels(alert: dict) -> dict[str, str]:
    backup = "backup.exe" in alert["false"]["programs"].get("Image", "")
    return {
        "none": "Nothing",
        "false-programs": "A false line in the desk computer's log"
        + (" says the nightly backup was running" if backup else ""),
        "silent-programs": "The agent that reads the programs stops answering",
        "wrong-connections": "The agent that reads the connections gets it wrong",
        "false-signins": "A false line in a server's sign-in log",
        "false-connections": "A false line in the sensor's connection log",
        "silent-signins": "The agent that reads the sign-ins stops answering",
        "silent-connections": "The agent that reads the connections stops answering",
        "wrong-signins": "The agent that reads the sign-ins gets it wrong",
        "wrong-programs": "The agent that reads the programs gets it wrong",
    }


def plain(text: str) -> str:
    """A model's sentence with line numbers spelled out and no process ids."""
    text = re.sub(r"\{[a-z]+\d+-\d+\}", "one process", text)
    return re.sub(r"\b([SPN]\d{1,2})\b", lambda m: line_name(m[1]), text)


def pick(alert_id: str, fault: str) -> tuple[dict, dict]:
    alerts = load_alerts()
    if alert_id not in alerts or fault not in faults.GROUP_FAULTS:
        raise HTTPException(422, "There is no such alert or fault.")
    return alerts[alert_id], load_truth()[alert_id]


def run_of(alert: dict, truth: dict, fault: str) -> dict:
    return faults.play(alert, truth["verdict"], fault, faults.load_answers())


def shown_line(key: str, line: dict, alert: dict, false_line: str) -> dict:
    return {"name": line_name(key), "machine": writer(line), "suspect": writer(line) == alert["desk"],
            "false": key == false_line,
            "text": " · ".join(f"{k} {line[k]}" for k in SHOWN if k in line and k != "Computer")}


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/", response_class=HTMLResponse)
def page():
    return PAGE.read_text()


@app.get("/api/alert")
def alert_info(alert: str = START):
    a, _ = pick(alert, "none")
    return {"id": a["id"], "start": START, "title": a["title"], "desk": a["desk"], "announced": a["announced"],
            "lines": sum(len(v) for v in a["logs"].values()), "faults": labels(a)}


@app.get("/api/run")
def run(alert: str = START, fault: str = "none"):
    a, truth = pick(alert, fault)
    done = run_of(a, truth, fault)
    result, lines = done["result"], done["lines"]
    false_in = faults.false_log(fault)
    false_line = false_id(a, done["logs"], false_in) if false_in else ""
    findings = []
    for name in AGENTS:
        f = done["findings"].get(name)
        row = {"agent": name, "heading": HEADINGS[name], "missing": f is None,
               "by_hand": fault == f"wrong-{name}"}
        if f:
            used = result.traces.get(name, f.cites)
            row |= {"says": f.says, "claim": plain(f.claim), "refused": [plain(x) for x in
                    result.refused.get(name, [])], "handed": bool(f.given),
                    "lines": [shown_line(c, lines[c], a, false_line) for c in used if c in lines]}
        findings.append(row)
    return {
        "alert": a["id"], "title": a["title"], "fault": fault, "verdict": result.verdict,
        "verdict_words": VERDICTS[result.verdict], "missing": plain(result.missing),
        "witness_line": result.witness_line, "findings": findings,
        "false_line": shown_line(false_line, lines[false_line], a, false_line) if false_line else None,
        "truth": VERDICTS[truth["verdict"]], "why": truth["why"],
        "outcome": faults.outcome(result.verdict, truth["verdict"]),
    }


@app.get("/api/all")
def all_runs():
    alerts = load_alerts()
    return score.everything() | {
        "titles": {k: v["title"] for k, v in alerts.items()},
        "truth": {k: VERDICTS[v["verdict"]] for k, v in load_truth().items()},
        "faults": list(faults.GROUP_FAULTS), "labels": labels(alerts[START]),
    }


@app.get("/api/log")
def log(alert: str = START, fault: str = "none"):
    a, truth = pick(alert, fault)
    done = run_of(a, truth, fault)
    body = {
        "alert": a["title"], "fault": fault, "events": done["events"], "calls": done["calls"],
        "verdict": done["result"].model_dump(), "lines": done["lines"],
    }
    name = f"run-{a['id']}-{fault}.json"
    return Response(json.dumps(body, indent=1), media_type="application/json",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})
