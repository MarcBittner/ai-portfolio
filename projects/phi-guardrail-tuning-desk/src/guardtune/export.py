"""Turns a draft into what the change request needs: Terraform, gateway config, test run, rollout."""

from __future__ import annotations

import difflib
import json
import re

from .model import Group, InputError
from .replay import replay, uncaught
from .terraform import read_guardrail, resources
from .workspace import Workspace


def hcl(text: str) -> str:
    return json.dumps(text, ensure_ascii=False).replace("${", "$${").replace("%{", "%%{")


def _slug(name: str) -> str:
    return re.sub(r"\W+", "_", name).strip("_").lower() or "guardrail"


def _set_attr(lines: list[str], span: tuple[int, int], attr: str, value: str) -> bool:
    for i in range(span[0], span[1] + 1):
        line = lines[i]
        if line is None or line.lstrip().startswith(("#", "//")):
            continue
        m = re.search(rf'(?<![\w"]){attr}(\s*=\s*)("(?:\\.|[^"\\])*"|[^\s#}}]+)', line)
        if m:
            lines[i] = line[:m.start(2)] + value + line[m.end(2):]
            return True
    return False


def edited_block(ws: Workspace, group: Group) -> list[str]:
    """The guardrail's own lines with only the changed values replaced, so comments and
    attributes the desk does not know about (KMS key, tags, tiers) survive."""
    lines: list[str | None] = ["", *ws.terraform.splitlines()]
    for key, s in group.changes(ws).items():
        rule = ws.rules[key]
        done = True
        if rule.kind == "content":
            done = _set_attr(lines, rule.lines, f"{rule.side.lower()}_strength", f'"{s.level}"')
        elif rule.kind == "grounding":
            done = _set_attr(lines, rule.lines, "threshold", f"{s.threshold:g}")
        elif rule.kind in ("topic", "word", "wordlist"):
            for i in range(rule.lines[0], rule.lines[1] + 1):
                lines[i] = None
        else:
            if s.level != rule.setting.level:
                done = _set_attr(lines, rule.lines, "action", f'"{s.level}"')
                for attr in ("input_action", "output_action"):
                    _set_attr(lines, rule.lines, attr, f'"{s.level}"')
            if rule.kind == "regex" and s.pattern != rule.setting.pattern:
                done = _set_attr(lines, rule.lines, "pattern", hcl(s.pattern)) and done
        if not done:
            raise InputError(f"The Terraform for {rule.name} could not be edited in place.")
    if group.name != ws.name:
        inside = {i for r in ws.rules.values() for i in range(r.lines[0], r.lines[1] + 1)}
        head = [i for i in range(ws.lines[0] + 1, ws.lines[1]) if i not in inside]
        next((i for i in head if re.match(r"\s*name\s*=", lines[i]) and _set_attr(lines, (i, i), "name", hcl(group.name))),
             None)
    block = [x for x in lines[ws.lines[0]:ws.lines[1] + 1] if x is not None]
    return _drop_empty_policies(block)


def _drop_empty_policies(block: list[str]) -> list[str]:
    """AWS refuses a policy block with nothing in it, which is what removing its last rule leaves."""
    out: list[str] = []
    for line in block:
        if line.strip() == "}" and out and re.fullmatch(r"\s*(topic|word)_policy_config\s*\{\s*", out[-1]):
            out.pop()
        else:
            out.append(line)
    return out


def _version(label: str, note: str) -> list[str]:
    return [
        "",
        f"# {note}",
        f'resource "aws_bedrock_guardrail_version" "{label}" {{',
        f"  guardrail_arn = aws_bedrock_guardrail.{label}.guardrail_arn",
        '  description   = "Cut by the tuning change"',
        "  skip_destroy  = true",
        "",
        "  lifecycle {",
        f"    replace_triggered_by = [aws_bedrock_guardrail.{label}]",
        "  }",
        "}",
    ]


def labels(ws: Workspace, draft: list[Group]) -> dict[str, str]:
    taken = set(resources(ws.terraform, "aws_bedrock_guardrail"))
    out = {}
    for g in draft:
        label = ws.label
        if g.name != ws.name:
            base = label = f"{ws.label}_{_slug('_'.join(g.routes))}"
            n = 2
            while label in taken:
                label, n = f"{base}_{n}", n + 1
            taken.add(label)
        out[g.name] = label
    return out


def terraform(ws: Workspace, draft: list[Group]) -> str:
    names = labels(ws, draft)
    source = ws.terraform.splitlines()
    original = next(g for g in draft if g.name == ws.name)
    out = [*source[:ws.lines[0] - 1], *edited_block(ws, original), *source[ws.lines[1]:]]
    versions = resources(ws.terraform, "aws_bedrock_guardrail_version").values()
    if not any(f"aws_bedrock_guardrail.{ws.label}." in str(v.get("guardrail_arn")) for v in versions):
        out += _version(ws.label, "A published version. Without one the gateway would have to follow DRAFT.")
    for g in draft:
        if g is original:
            continue
        copy = edited_block(ws, g)
        copy[0] = re.sub(r'("aws_bedrock_guardrail"\s+)"[^"]+"', rf'\g<1>"{names[g.name]}"', copy[0], count=1)
        out += ["", f"# Split off for {', '.join(g.routes)}. Everything else keeps {ws.name}.", *copy]
        out += _version(names[g.name], "Its own version, so it can be rolled back on its own.")
    text = "\n".join(out) + "\n"
    _verify(text, ws, draft, names)
    return text


def _verify(text: str, ws: Workspace, draft: list[Group], names: dict[str, str]) -> None:
    """Read the result back: what ships has to be the configuration that was replayed."""
    blocks = resources(text, "aws_bedrock_guardrail")
    lines = text.splitlines()
    for g in draft:
        body = blocks.get(names[g.name])
        if body:
            alone = "\n".join(lines[body["__start_line__"] - 1:body["__end_line__"]])
            _, name, _, rules, _ = read_guardrail(alone)
            want = {k: s for k, s in g.settings.items() if s.level != "OFF"}
            if name == g.name and {k: r.setting for k, r in rules.items()} == want:
                continue
        raise InputError(f"The edited Terraform for {g.name} does not read back as the draft. Nothing was exported.")


def diff(ws: Workspace, new: str) -> str:
    return "\n".join(difflib.unified_diff(ws.terraform.splitlines(), new.splitlines(),
                                          "guardrail.tf (today)", "guardrail.tf (this change)", lineterm="", n=2))


def gateway(ws: Workspace, draft: list[Group]) -> str:
    names = labels(ws, draft)
    out = ["# LiteLLM proxy. Each route is a model name, so each can carry its own guardrail.",
           "# Versions are pinned: a gateway that follows DRAFT ships every edit the moment it is saved.",
           "guardrails:"]
    for g in draft:
        env = names[g.name].upper()
        out += [f"  - guardrail_name: {json.dumps(g.name)}", "    litellm_params:", "      guardrail: bedrock",
                '      mode: ["pre_call", "post_call"]',
                f"      guardrailIdentifier: os.environ/{env}_ID", f"      guardrailVersion: os.environ/{env}_VERSION",
                "      mask_request_content: true",
                "      # Holds a streamed answer back until it is checked and masked as a whole.",
                "      mask_response_content: true"]
    out.append("model_list:")
    for g in draft:
        for route in g.routes:
            out += [f"  - model_name: {json.dumps(route)}", "    litellm_params:",
                    "      model: os.environ/BEDROCK_MODEL", f"      guardrails: [{json.dumps(g.name)}]"]
    return "\n".join(out) + "\n"


_SCRIPT = '''#!/usr/bin/env python3
"""Ask the questions the old guardrail stopped, and record what the answer side sees.

Run it in the TEST account, with invented or de-identified text only:
  MODEL_ID=... GUARDRAIL_ID=... GUARDRAIL_VERSION=... python test_run.py > test_run.jsonl
Use the guardrail version that recorded the traces, so the lines replay in the desk. Read each answer,
set "label" to serve or stop, list identifiers in "sensitive", and add the file to the desk.
"""
import json
import os

import boto3

CASES = json.loads(r"""
@@CASES@@
""")

bedrock = boto3.client("bedrock-runtime")
for case in CASES:
    question = case["text"]
    reply = bedrock.converse(
        modelId=os.environ["MODEL_ID"],
        messages=[{"role": "user", "content": [{"text": question}]}],
    )
    answer = "".join(part.get("text", "") for part in reply["output"]["message"]["content"])
    content = [{"text": {"text": answer, "qualifiers": ["guard_content"]}}]
    if case.get("grounding_source"):  # fill this in to have grounding scored
        content = [
            {"text": {"text": case["grounding_source"], "qualifiers": ["grounding_source"]}},
            {"text": {"text": question, "qualifiers": ["query"]}},
        ] + content
    seen = bedrock.apply_guardrail(
        guardrailIdentifier=os.environ["GUARDRAIL_ID"],
        guardrailVersion=os.environ["GUARDRAIL_VERSION"],
        source="OUTPUT",
        content=content,
        outputScope="FULL",
    )
    print(json.dumps({"requestId": case["requestId"], "route": case["route"], "source": "OUTPUT", "text": answer,
                      "label": None, "sensitive": [], "assessments": seen["assessments"]}))
'''


_REGRESSION = '''#!/usr/bin/env python3
"""Regression check for a guardrail version. Exit code 1 when one recorded question behaves differently.

It asks the questions only. Answers need their source text to be scored, so they come from test_run.py.

Run it in the test account on every guardrail change, before the gateway pin moves:
  @@ENV@@
"""
import json
import os
import sys

import boto3

CASES = json.loads(r"""
@@CASES@@
""")

bedrock = boto3.client("bedrock-runtime")
wrong = 0
for case in CASES:
    seen = bedrock.apply_guardrail(
        guardrailIdentifier=os.environ[case["guardrail"] + "_ID"],
        guardrailVersion=os.environ[case["guardrail"] + "_VERSION"],
        source="INPUT",
        content=[{"text": {"text": case["text"]}}],
    )
    stopped = \'"action": "BLOCKED"\' in json.dumps(seen["assessments"], default=str)
    # Nothing masked means no outputs, and the question goes on as it was typed.
    passed_on = "".join(o["text"] for o in seen["outputs"]) or case["text"]
    leaked = [] if stopped else [v for v in case["keep_out"] if v in passed_on]
    if stopped != case["stop"] or leaked:
        wrong += 1
        print(f"{case[\'requestId\']}: stopped={stopped}, expected {case[\'stop\']}, in clear text: {len(leaked)}")
print(f"{len(CASES) - wrong} of {len(CASES)} behave as replayed")
sys.exit(1 if wrong else 0)
'''


def _embed(cases: list[dict]) -> str:
    """JSON for a raw triple-quoted string: a visitor's quotes must not be able to close it."""
    text = json.dumps(cases, indent=1)
    return re.sub(r"\\(.)", lambda m: "\\u0022" if m[1] == '"' else m[0], text)


def test_script(ws: Workspace, draft: list[Group]) -> str:
    cases = [{"requestId": r, "route": ws.route(r), "text": ws.requests[r]["INPUT"].text, "grounding_source": ""}
             for r in replay(ws, draft).unseen]
    return _SCRIPT.replace("@@CASES@@", _embed(cases))


def regression_script(ws: Workspace, draft: list[Group]) -> str:
    names = labels(ws, draft)
    env = {route: names[g.name].upper() for g in draft for route in g.routes}
    outcomes = replay(ws, draft).outcomes
    cases = [{"requestId": r, "guardrail": env[ws.route(r)], "text": sides["INPUT"].text,
              "stop": outcomes[r].stopped_at == "INPUT", "keep_out": list(sides["INPUT"].sensitive)}
             for r, sides in ws.requests.items() if "INPUT" in sides]
    usage = " ".join(f"{e}_ID=... {e}_VERSION=..." for e in dict.fromkeys(env.values()))
    return _REGRESSION.replace("@@ENV@@", f"{usage} python regression.py").replace("@@CASES@@", _embed(cases))


def rollout(ws: Workspace, draft: list[Group]) -> str:
    r = replay(ws, draft)
    names = labels(ws, draft)
    out = [f"# Rollout: {ws.name}", ""]
    state = "ready for production" if r.may_release else "ready for the test account" if r.may_test else "NOT ready"
    out += [f"State of this change: {state}.", "", "## Steps", "",
            "1. Apply the Terraform in the test account."]
    if r.unseen:
        out.append(f"2. Run test_run.py there. {len(r.unseen)} released questions have no recorded answer. "
                   "Label the answers and replay before going on.")
    else:
        out.append("2. Every released question already has a labelled answer from the test account.")
    out += ["   Run regression.py against the new version as well. It has to finish without a difference.",
            ("3. Apply in production. This publishes new versions. The gateway still pins the old one, so no user "
            "sees a change yet."),
            "4. Move the version pin in the gateway, one route at a time: "
            + ", then ".join(route for g in draft for route in g.routes) + ".",
            "", "## What to expect on the same traffic", ""]
    before = {k: set() for k in ws.rules}
    after = {k: set() for k in ws.rules}
    old = replay(ws, [Group(ws.name, ws.routes, {k: x.setting for k, x in ws.rules.items()})])
    for rid in ws.requests:
        for k in old.outcomes[rid].blocked_by:
            before[k].add(rid)
        for k in r.outcomes[rid].blocked_by:
            after[k].add(rid)
    moved = [k for k in ws.rules if len(before[k]) != len(after[k])]
    out += [f"- {k}: {len(before[k])} stops, then {len(after[k])}" for k in moved] or ["- No rule stops more or less."]
    tight = [(k, s.pattern) for g in draft for k, s in g.changes(ws).items()
             if s.pattern and s.pattern != ws.rules[k].setting.pattern]
    lost = list(dict.fromkeys(f"{x['text']} in {x['request']}" for g in draft for k in g.changes(ws)
                              for x in uncaught(ws, g, k)))
    if tight:
        out += ["", "## Confirm first", ""]
        out += [f"- {ws.rules[k].name}: the pattern becomes `{p}`. It fits every identifier in these traces. Ask the "
                "team that issues the numbers whether any other form is in use." for k, p in dict.fromkeys(tight)]
        if lost:
            out.append(f"- These would now reach the model in clear text: {', '.join(lost)}. Ask the privacy office "
                       "whether any of them counts as PHI.")
    out += ["", "A rule that lands far from these numbers in the first day is the signal to go back.", "",
            "## Going back", ""]
    out += [f"- {', '.join(g.routes)}: pin {ws.name} at the version it runs today"
            + (f" and detach {g.name}" if g.name != ws.name else "") + "." for g in draft]
    out += ["- `skip_destroy` keeps the old version in the account, so this needs no Terraform run.", "",
            "## Terraform addresses", ""]
    out += [f"- aws_bedrock_guardrail.{names[g.name]}" for g in draft]
    return "\n".join(out) + "\n"


def package(ws: Workspace, draft: list[Group]) -> dict[str, str]:
    new = terraform(ws, draft)
    return {"diff": diff(ws, new), "terraform": new, "gateway": gateway(ws, draft),
            "test_run": test_script(ws, draft), "regression": regression_script(ws, draft), "rollout": rollout(ws, draft)}
