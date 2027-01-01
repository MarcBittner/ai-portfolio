"""What the flow talks to here: the two lists, the recorded answers, a stand-in for Ironclad."""

import copy
import csv
import hashlib
import json
from pathlib import Path

from .runner import Dropped, Run

ROOT = Path(__file__).resolve().parents[2]
CHANGE_QUESTION = "When do we change an agreement instead of writing a new one?"
CHOICES = (
    "Never, always a new one",
    "When we have any agreement with that company",
    "When we have one that still runs, for the same kind of work",
)
RECEIVED = "2027-01-04T09:00:00Z"
IRONCLAD = "https://ironcladapp.com/public/api/v1"


def read_csv(path, **options):
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle, **options))


FLOW = json.loads((ROOT / "flow/intake-flow.json").read_text(encoding="utf-8"))
RULES = read_csv(ROOT / "flow/rules.csv")
AGREEMENTS = read_csv(ROOT / "data/agreements.csv")
RECORDED = json.loads((ROOT / "data/recorded-answers.json").read_text(encoding="utf-8"))
FORMS = json.loads((Path(__file__).parent / "forms.json").read_text(encoding="utf-8"))
CASES = read_csv(ROOT / "data/cases.psv", delimiter="|", quoting=csv.QUOTE_NONE)
BY_ID = {case["id"]: case for case in CASES}


def rules_with(choice):
    """The rule list with the one row the visitor may change."""
    rows = copy.deepcopy(RULES)
    for row in rows:
        if row["when"] == CHANGE_QUESTION:
            row["then"] = choice
    return rows


class World:
    """One visitor's lists and outside systems for one run. Nothing is shared between runs."""

    def __init__(self, case, rules, company="", status="", workflow="", approval=None, forms=None,
                 agreements=None, answers=None, drop=()):
        self.case = case
        self.lists = {"Legal rules": rules, "Agreements": AGREEMENTS if agreements is None else agreements}
        self.row = {"ID": case["id"], "ChosenCompany": company, "Status": status,
                    "IroncladWorkflowId": workflow, "Reason": ""}
        self.approval_answer = approval
        self.forms = FORMS if forms is None else forms
        self.answers = RECORDED["answers"] if answers is None else answers
        self.drop = set(drop)  # failures a test or a caller wants: "claude", "form", "launch", "answer", "keep"
        self.parameters = {"claudeModel": "recorded", "claudeApiKey": "not-used", "ironcladToken": "not-used"}
        self.sent = []

    def trigger(self):
        return {"ID": self.case["id"], "Message": self.case["text"],
                "RequesterEmail": f"{self.case['from']}@example.com", "Created": RECEIVED,
                "ChosenCompany": self.row["ChosenCompany"]}

    def connector(self, operation, parameters):
        if operation == "GetItems":
            return {"value": self.lists[parameters["table"]]}
        if operation == "GetItem":
            return dict(self.row)
        if operation == "PatchItem":
            changes = {k.removeprefix("item/"): v for k, v in parameters.items() if k.startswith("item/")}
            if "keep" in self.drop and changes.get("Status") == "opened":
                raise Dropped("the list did not answer")
            self.row.update(changes)
            return dict(self.row)
        raise NotImplementedError(operation)

    def approval(self, parameters):
        return self.approval_answer

    def http(self, request):
        uri = request["uri"]
        if uri == "https://api.anthropic.com/v1/messages":
            return self._claude(request["body"])
        if uri.startswith(f"{IRONCLAD}/workflow-schemas/"):
            if "form" in self.drop:
                raise Dropped("Ironclad did not answer")
            return self.forms[uri.split("/workflow-schemas/")[1].split("?")[0]]
        if uri == f"{IRONCLAD}/workflows" and request["method"] == "POST":
            return self._launch(request)
        raise Dropped(f"No system answers at {uri}")

    def _claude(self, body):
        if "claude" in self.drop:
            raise Dropped("Claude did not answer")
        message = body["messages"][0]["content"].split("<message>\n", 1)[1].rsplit("\n</message>", 1)[0]
        case = next((c for c in CASES if c["text"] == message), None)
        if case is None or case["id"] not in self.answers:
            raise Dropped("There is no recorded answer for this message")
        answer = json.dumps(self.answers[case["id"]])
        return {"content": [{"type": "text", "text": answer}], "stop_reason": "end_turn"}

    def _launch(self, request):
        """Stand-in for Ironclad: it refuses what the form says it would, and sends nothing on."""
        if "launch" in self.drop:
            raise Dropped("Ironclad did not answer")
        body, email = request["body"], request["headers"].get("x-as-user-email")
        form = self.forms[body["template"]]["schema"]
        absent = [k for k, f in form.items() if f["required"] == "always" and k not in body["attributes"]]
        if not email or absent:
            raise Dropped(f"Ironclad refused the request: {absent}")
        self.sent.append({"method": "POST", "url": request["uri"], "headers": {"x-as-user-email": email},
                          "body": body})
        if "answer" in self.drop:
            raise Dropped("the request arrived but the answer was lost")
        number = int(hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:6], 16)
        return {"id": f"WF-{number % 10000:04d}", "status": "active"}


def run(world, flow=FLOW):
    one = Run(flow, world, world.trigger())
    end = one.start()
    return {"end": end, "result": one.outputs.get("Result"), "steps": one.status, "world": world}
