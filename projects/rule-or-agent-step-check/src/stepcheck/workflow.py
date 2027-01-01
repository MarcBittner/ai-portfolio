"""A rule as a workflow definition, its acceptance cases, and a small reader for the operators used."""

import csv
import io
import json
import zipfile

from .judge import judge
from .rules import FEATURES

SCHEMA = "https://schema.management.azure.com/providers/Microsoft.Logic/schemas/2016-06-01/workflowdefinition.json#"
NUMBERS = ["value_usd", "quantity", "age_years"]
OPERATORS = {">": "greater", "<=": "lessOrEquals", "==": "equals"}


def expression(conditions):
    parts = []
    for feature, op, value in conditions:
        pair = [f"@triggerBody()?['{feature}']", value]
        parts.append({"not": {"equals": pair}} if op == "!=" else {OPERATORS[op]: pair})
    return {"and": parts}


def build(rule):
    def then(name):
        return {name: ["Succeeded"]}

    actions = {"Start_with_the_else_answer": {
        "type": "InitializeVariable", "runAfter": {},
        "inputs": {"variables": [{"name": "decision", "type": "String", "value": rule.default}]}}}
    previous = "Start_with_the_else_answer"
    for i, (conditions, decision) in enumerate(rule.branches, 1):
        name = f"Rule_line_{i}"
        actions[name] = {
            "type": "If", "runAfter": then(previous), "expression": expression(conditions),
            "actions": {f"Answer_line_{i}": {"type": "SetVariable", "runAfter": {},
                                             "inputs": {"name": "decision", "value": decision}}},
            "else": {"actions": {}}}
        previous = name
    actions["Respond"] = {"type": "Response", "kind": "Http", "runAfter": then(previous),
                          "inputs": {"statusCode": 200, "body": {"decision": "@variables('decision')"}}}
    properties = {f: {"type": "integer" if f in NUMBERS else "string"} for f in FEATURES}
    return {"$schema": SCHEMA, "contentVersion": "1.0.0.0",
            "triggers": {"manual": {"type": "Request", "kind": "Http",
                                    "inputs": {"schema": {"type": "object", "properties": properties}}}},
            "actions": actions, "outputs": {}}


def truth(expr, inputs):
    (operator, arguments), = expr.items()
    if operator == "and":
        return all(truth(a, inputs) for a in arguments)
    if operator == "not":
        return not truth(arguments, inputs)
    if operator not in ("equals", "greater", "lessOrEquals"):
        raise ValueError(f"This reader does not know the operator {operator!r}")
    reference, value = arguments
    actual = inputs[reference.split("'")[1]]
    if operator == "equals":
        return actual == value
    return actual > value if operator == "greater" else actual <= value


def run(definition, inputs):
    variables, done = {}, set()

    def act(actions):
        waiting = dict(actions)
        while waiting:
            name = next(n for n, a in waiting.items() if set(a["runAfter"]) <= done)
            action = waiting.pop(name)
            kind = action["type"]
            if kind == "InitializeVariable":
                for v in action["inputs"]["variables"]:
                    variables[v["name"]] = v["value"]
            elif kind == "SetVariable":
                variables[action["inputs"]["name"]] = action["inputs"]["value"]
            elif kind == "If":
                branch = action if truth(action["expression"], inputs) else action["else"]
                act(branch["actions"])
            elif kind != "Response":
                raise ValueError(f"This reader does not know the action {kind!r}")
            done.add(name)

    act(definition["actions"])
    return variables["decision"]


def typed(row):
    return {k: int(v) if k in NUMBERS else v for k, v in row.items()}


def spec(step, verdict):
    rule = verdict["rule"]
    n = verdict["score"][1]
    lines = "\n".join(f"- {line}" for line in rule.lines())
    return f"""# {step.name}: build notes

User story: as {step.person}, who decides this step today, I want the clear answer filled in when the
request arrives, so that the item does not wait for me.

The rule:
{lines}

Acceptance criteria:
1. For each row of acceptance_cases.csv the workflow returns expected_decision in at least
   {verdict['score_all']} of 200 rows. Expected decisions are what people decided.
2. Rows that differ are shown to {step.person} before launch and accepted or turned into a new line.
3. The test on the held items repeated {verdict['score'][0]} of {n}.

workflow.json uses the Logic Apps workflow definition language. It is a starting point for the developer,
not a package that imports with one click. It passes Microsoft's published Logic Apps schema; Power Automate
has not loaded it.
All data here is made up.
"""


def package(step, allowed):
    verdict = judge(step, allowed)
    if verdict["answer"] != "rule":
        raise ValueError("Only a step answered “A rule” has a download.")
    cases = step.cases[-(len(step.cases) // 3):]
    table = io.StringIO()
    writer = csv.writer(table, lineterminator="\n")
    writer.writerow(["case_id", *FEATURES, "expected_decision"])
    for row in cases:
        writer.writerow([row["case_id"], *(row[f] for f in FEATURES), row["decision"]])
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as files:
        files.writestr("workflow.json", json.dumps(build(verdict["rule"]), indent=2))
        files.writestr("acceptance_cases.csv", table.getvalue())
        files.writestr("build_notes.md", spec(step, verdict))
    return out.getvalue()
