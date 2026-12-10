"""Labelled stacks: does the tool give the right verdict, against the shortcut of converting and applying?"""

from __future__ import annotations

from .plan import build
from .template import load

_Q = {"id": "u", "name": "q", "fifo_queue": False, "visibility_timeout_seconds": 30, "message_retention_seconds": 345600, "tags": {}}
_DB = {"id": "d", "identifier": "d", "engine": "postgres", "instance_class": "db.t3.small", "storage_encrypted": False, "multi_az": False,
       "deletion_protection": False, "publicly_accessible": False, "tags": {}}
_SG = {"id": "sg-1", "name": "web", "description": "Web", "vpc_id": "vpc-1", "ingress": [], "tags": {}}


def _doc(kind: str, **props) -> dict:
    return {"Resources": {"R": {"Type": kind, "Properties": props}}}


QUEUE = _doc("AWS::SQS::Queue", QueueName="q")
DB = _doc("AWS::RDS::DBInstance", DBInstanceIdentifier="d", Engine="postgres", DBInstanceClass="db.t3.small")


def _sg(desc: str) -> dict:
    return _doc("AWS::EC2::SecurityGroup", GroupName="web", GroupDescription=desc, VpcId="vpc-1")


CASES = [
    ("Queue left on defaults, running on defaults", QUEUE, _Q, "ready"),
    ("Only CloudFormation's own aws: tags differ", QUEUE, {**_Q, "tags": {"aws:cloudformation:stack-name": "s"}}, "ready"),
    ("Database matches exactly", DB, _DB, "ready"),
    ("Queue timeout raised by hand, template silent", QUEUE, {**_Q, "visibility_timeout_seconds": 600}, "changes"),
    ("Tag added in the console", QUEUE, {**_Q, "tags": {"owner": "data"}}, "changes"),
    ("Database resized in the console", DB, {**_DB, "instance_class": "db.r6g.xlarge"}, "changes"),
    ("Database restored from an encrypted snapshot", DB, {**_DB, "storage_encrypted": True}, "blocked"),
    ("Firewall description edited in the template", _sg("Web servers"), _SG, "blocked"),
    ("Queue name changed in the template", _doc("AWS::SQS::Queue", QueueName="q-v2"), _Q, "blocked"),
    ("Nobody looked at what is running", QUEUE, None, "unverified"),
]


def run() -> dict:
    rows = []
    for name, doc, live, expected in CASES:
        got = build(load_doc(doc), {} if live is None else {"R": live})["state"]
        rows.append({"case": name, "expected": expected, "got": got, "ok": got == expected, "baseline": "ready", "baseline_ok": expected == "ready"})
    classes = {c: {"cases": sum(r["expected"] == c for r in rows), "tool": sum(r["ok"] for r in rows if r["expected"] == c),
                   "shortcut": sum(r["baseline_ok"] for r in rows if r["expected"] == c)} for c in ("ready", "changes", "blocked", "unverified")}
    return {"rows": rows, "classes": classes, "total": len(rows), "correct": sum(r["ok"] for r in rows), "baseline_correct": sum(r["baseline_ok"] for r in rows)}


def load_doc(doc: dict) -> dict:
    import json

    return load(json.dumps(doc))
