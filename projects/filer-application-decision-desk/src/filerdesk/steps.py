"""The five functions behind the state machine. Each can run twice for one application:
a step that saved its work and then lost the answer is called again."""

import json
import secrets

from . import checks, document
from .asl import StepError
from .store import digest

LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def read_document(event: dict, aws) -> dict:
    source = event["document"]
    text = aws.get_version(source["key"], source["version"])
    if digest(text) != source["sha256"]:
        raise StepError("Document.Changed", "The stored document is not the one that was submitted.")
    reading = document.read(text)
    for name, fact in reading.items():
        fact["label"] = document.LABELS[name]
    aws.put(f"readings/{event['run']}.json", json.dumps(reading))
    return {"key": f"readings/{event['run']}.json", "found": sum(f["value"] is not None for f in reading.values())}


def check_application(event: dict, aws) -> dict:
    if event.get("cleanup"):
        aws.delete(event["document"]["key"])
    reading = json.loads(aws.get(event["reading"]["key"]))
    form = event["form"]
    already = aws.query(
        "select a.number from access_numbers n join applications a on a.id = n.application"
        " where a.room = ? and n.tax_number = ? and a.id <> ?",
        (aws.room, form["tax_number"], event["application"]),
    )
    results = checks.run(form, reading, event["submitted_on"], already[0]["number"] if already else None)
    return {"results": results, "outcome": checks.outcome(results)}


STATUS = {checks.PASS: "READY", checks.REVIEW: "REVIEW", checks.FAIL: "MUST_RETURN"}


def open_decision(event: dict, aws) -> dict:
    data = event["input"]
    aws.query(
        "update applications set status = ? where id = ? and run = ?",
        (STATUS[data["checks"]["outcome"]], data["application"], data["run"]),
    )
    return {}


def issue_access(event: dict, aws) -> dict:
    number = "AC-" + "".join(secrets.choice(LETTERS) for _ in range(8))
    aws.query(
        "insert into access_numbers (application, run, number, tax_number) values (?, ?, ?, ?)"
        " on conflict (application) do nothing",
        (event["application"], event["run"], number, event["form"]["tax_number"]),
    )
    saved = aws.query("select number from access_numbers where application = ?", (event["application"],))[0]["number"]
    return {"number": saved, "found_saved": saved != number}


def return_to_filer(event: dict, aws) -> dict:
    failed = [f"{c['title']}: {c['detail']}" for c in event["checks"]["results"] if c["result"] == checks.FAIL]
    note = event["decision"]["note"]
    body = "\n".join([*failed, *([f"From the examiner: {note}"] if note else [])])
    aws.query("insert into letters (run, body) values (?, ?) on conflict (run) do nothing", (event["run"], body))
    return {"reasons": len(failed)}


FUNCTIONS = {
    f"filerdesk.steps.{f.__name__}": f for f in (read_document, check_application, open_decision, issue_access, return_to_filer)
}
