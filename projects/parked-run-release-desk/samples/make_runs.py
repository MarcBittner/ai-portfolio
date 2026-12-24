"""Writes runs.json and contracts.json for both sample accounts. All jobs are invented."""

import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).parent
OUT = HERE.parent / "src/parkedrun/samples"
EXPORTED = "2026-12-17T09:00:00Z"


def definition(path, account):
    text = (HERE / "terraform" / path).read_text()
    for name, value in {
        "lambda": f"arn:aws:lambda:eu-west-1:{account}:function",
        "queue_url": f"https://sqs.eu-west-1.amazonaws.com/{account}/case-notices",
        "table_name": "review-packages",
    }.items():
        text = text.replace("${%s}" % name, value)
    return text


def content(name, start, state="MedicalReview", market=None, old=False):
    data = {"job": name, "brief_key": f"briefs/{name}.md"}
    if market:
        data["market"] = market
    entered = data | {"draft": {"text_key": f"drafts/{name}.md"}}
    if state == "MedicalReview":
        entered["citations"] = {"list_key": f"citations/{name}.json", "unmatched": 0}
    source = "2026.49-content-review.asl.json" if old else "2026.50/content-review.asl.json"
    return "content-review", source, name, start, state, data, entered


def safety(name, start):
    data = {"job": name, "source": "mailbox"}
    entered = data | {"report": {"report_key": f"reports/{name}.json"}}
    return "safety-intake", "2026.50/safety-intake.asl.json", name, start, "SafetyReview", data, entered


def congress(name, start, state):
    data = {"job": name, "notes": "", "embargo": "2026-12-21T07:00:00Z"}
    entered = data | {"notes": f"notes/{name}.md", "step": {"tool": "ask_editor" if state == "AskEditor" else "write"}}
    if state == "WaitForEmbargo":
        entered["summary"] = {"summary_key": f"summaries/{name}.md"}
    return "congress-summary", "2026.50/congress-summary.asl.json", name, start, state, data, entered


RUNS = {
    "production": [
        content("cr-1018-heart-failure-leaflet", "2026-12-08T09:12:00Z", old=True),
        content("cr-1022-migraine-slides", "2026-12-09T15:40:00Z", old=True),
        content("cr-1031-asthma-leaflet", "2026-12-11T10:05:00Z"),
        content("cr-1034-eczema-web-page", "2026-12-12T08:30:00Z"),
        content("cr-1037-vaccine-email", "2026-12-14T11:20:00Z"),
        content("cr-1039-diabetes-poster", "2026-12-15T09:00:00Z", market="DE"),
        content("cr-1040-gout-brochure", "2026-12-15T14:45:00Z"),
        content("cr-1042-epilepsy-video", "2026-12-16T10:10:00Z", market="FR"),
        content("cr-1043-psoriasis-app-copy", "2026-12-17T08:55:00Z", state="CheckCitations"),
        safety("si-208-rash-report", "2026-12-14T11:00:00Z"),
        safety("si-211-dizziness-report", "2026-12-15T08:00:00Z"),
        safety("si-212-nausea-report", "2026-12-15T13:25:00Z"),
        safety("si-214-fainting-report", "2026-12-16T07:50:00Z"),
        safety("si-215-headache-report", "2026-12-16T12:15:00Z"),
        safety("si-216-swelling-report", "2026-12-16T15:00:00Z"),
        congress("cs-66-oncology-day-one", "2026-12-10T19:00:00Z", "WaitForEmbargo"),
        congress("cs-67-oncology-day-two", "2026-12-11T09:30:00Z", "WaitForEmbargo"),
        congress("cs-68-cardiology-posters", "2026-12-13T16:00:00Z", "WaitForEmbargo"),
        congress("cs-70-neurology-late-breakers", "2026-12-15T10:00:00Z", "AskEditor"),
        congress("cs-71-respiratory-abstracts", "2026-12-16T09:00:00Z", "AskEditor"),
        congress("cs-72-dermatology-symposium", "2026-12-16T17:30:00Z", "AskEditor"),
        congress("cs-73-rheumatology-posters", "2026-12-17T08:58:00Z", "WriteSummary"),
    ],
    "staging": [
        content("cr-test-801", "2026-12-17T08:40:00Z", market="GB"),
        congress("cs-test-44", "2026-12-17T08:45:00Z", "WaitForEmbargo"),
    ],
}


def shape(*required, **optional):
    properties = dict.fromkeys(required, {"type": "string"}) | {k: {"type": v} for k, v in optional.items()}
    return {"type": "object", "required": list(required), "properties": properties}


CONTRACTS = {
    "code": {
        "draft-writer:2026.47": {"accepts": shape("job", "brief_key"), "returns": {"text_key": "drafts/x.md"}},
        "cite-check:2026.47": {
            "accepts": shape("job", "draft"),
            "returns": {"list_key": "citations/x.json", "unmatched": 0},
        },
        "request-approval:2026.47": {"accepts": shape("job", "ask"), "returns": {}},
        "format-refs:2026.38": {"accepts": shape("job", "citations"), "returns": {"references_key": "refs/x.json"}},
        "render-package:2026.50": {"accepts": shape("job"), "returns": {"file_key": "packages/x.zip"}},
        "render-package:2026.51": {
            "accepts": shape("job", "market"),
            "returns": {"file_key": "packages/x.zip", "manifest_key": "packages/x.json"},
        },
        "read-report:2026.47": {"accepts": shape("job", "source"), "returns": {"report_key": "reports/x.json"}},
        "file-case:2026.44": {"accepts": shape("job", "report", "officer"), "returns": {"case_id": "C-1"}},
        "plan-step:2026.50": {"accepts": shape("job", "notes"), "returns": {"tool": "search", "query": "x"}},
        "plan-step:2026.51": {"accepts": shape("job", "notes"), "returns": {"action": "search", "query": "x"}},
        "search-abstracts:2026.47": {"accepts": shape("job", "query"), "returns": "notes/x.md"},
        "write-summary:2026.47": {"accepts": shape("job", "notes"), "returns": {"summary_key": "summaries/x.md"}},
        "publish-summary:2026.47": {"accepts": shape("job", "summary"), "returns": {"url": "https://example.org/x"}},
    },
    "callbacks": {
        "MedicalReview": {"decision": "approved", "reviewer": "M-07"},
        "SafetyReview": {"reportable": True, "officer": "S-02"},
        "AskEditor": "notes/x.md",
    },
    "starts": {
        "content-review": {"job": "new-run", "brief_key": "briefs/x.md", "market": "GB"},
        "safety-intake": {"job": "new-run", "source": "mailbox"},
        "congress-summary": {"job": "new-run", "notes": "", "embargo": "2026-12-28T07:00:00Z"},
    },
}


def export(account, rows):
    definitions, executions = {}, []
    for machine, source, name, start, state, data, entered in rows:
        text = definition(source, account)
        key = hashlib.sha256(text.encode()).hexdigest()[:12]
        definitions[key] = text
        began = datetime.fromisoformat(start)
        at = (began + timedelta(minutes=2)).astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        kind = "WaitStateEntered" if state == "WaitForEmbargo" else "TaskStateEntered"
        executions.append(
            {
                "executionArn": f"arn:aws:states:eu-west-1:{account}:execution:{machine}:{name}",
                "stateMachineArn": f"arn:aws:states:eu-west-1:{account}:stateMachine:{machine}",
                "name": name,
                "status": "RUNNING",
                "startDate": start,
                "definitionKey": key,
                "events": [
                    {
                        "id": 1,
                        "type": "ExecutionStarted",
                        "timestamp": start,
                        "executionStartedEventDetails": {"input": json.dumps(data)},
                    },
                    {
                        "id": 9,
                        "type": kind,
                        "timestamp": at,
                        "stateEnteredEventDetails": {"name": state, "input": json.dumps(entered)},
                    },
                ],
            }
        )
    return {"exportedAt": EXPORTED, "definitions": definitions, "executions": executions}


for sample, number in {"production": "111111111111", "staging": "222222222222"}.items():
    folder = OUT / sample
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "runs.json").write_text(json.dumps(export(number, RUNS[sample]), indent=1) + "\n")
    (folder / "contracts.json").write_text(json.dumps(CONTRACTS, indent=1) + "\n")
