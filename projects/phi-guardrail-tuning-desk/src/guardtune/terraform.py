"""Reads one aws_bedrock_guardrail resource and remembers which lines each rule sits on."""

from __future__ import annotations

import re

import hcl2
from hcl2 import SerializationOptions
from lark.exceptions import LarkError

from .model import CONTENT_TYPES, InputError, Rule, Setting

_ESCAPES = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\"}


def unquote(value, where: str) -> str:
    if not (isinstance(value, str) and len(value) >= 2 and value[0] == value[-1] == '"'):
        shown = str(value).removeprefix("${").removesuffix("}")
        raise InputError(f"{where} is {shown}. Put the literal value in, so the desk can replay it.")
    body = value[1:-1]
    if re.search(r"(?<!\$)\$\{", body):
        raise InputError(f"{where} contains {body}. Put the literal value in, so the desk can replay it.")
    return re.sub(r"\\(.)", lambda m: _ESCAPES.get(m[1], m[0]), body).replace("$${", "${")


def _blocks(parent: dict, name: str) -> list[dict]:
    got = parent.get(name, [])
    return [b for b in (got if isinstance(got, list) else [got]) if isinstance(b, dict)]


def _side_actions(block: dict, action: str, where: str) -> None:
    for attr in ("input_action", "output_action"):
        if attr in block and unquote(block[attr], f"{where} {attr}") != action:
            raise InputError(f"{where} has a different {attr}. The desk reads one action per rule.")
    for attr in ("input_enabled", "output_enabled"):
        if str(block.get(attr, "true")).lower() != "true":
            raise InputError(f"{where} sets {attr}. The desk reads rules that are on for both sides.")


def _lines(block: dict) -> tuple[int, int]:
    return block["__start_line__"], block["__end_line__"]


def resources(text: str, kind: str) -> dict[str, dict]:
    try:
        doc = hcl2.loads(text if text.endswith("\n") else text + "\n",
                         serialization_options=SerializationOptions(with_meta=True))
    except RecursionError:
        raise InputError("The Terraform is nested too deeply to read.") from None
    except (LarkError, ValueError, TypeError, AttributeError, KeyError, IndexError) as exc:
        line = getattr(exc, "line", None)
        at = f"at line {line}" if isinstance(line, int) and line > 0 else "at the end of the file"
        raise InputError(f"The Terraform does not parse {at}.") from None
    found = {}
    for res in doc.get("resource", []):
        for rtype, named in res.items():
            if rtype.strip('"') == kind and isinstance(named, dict):
                found |= {label.strip('"'): body for label, body in named.items() if isinstance(body, dict)}
    return found


def read_guardrail(text: str) -> tuple[str, str, tuple[int, int], dict[str, Rule], list[str]]:
    found = resources(text, "aws_bedrock_guardrail")
    if not found:
        raise InputError("There is no aws_bedrock_guardrail resource in this Terraform.")
    label, body = next(iter(found.items()))
    notes = [f"Only {label} is read. Left alone: {', '.join(list(found)[1:])}."] if len(found) > 1 else []
    if any(b.get("dynamic") for b in [body, *(x for v in body.values() if isinstance(v, list)
                                              for x in v if isinstance(x, dict))]):
        raise InputError("The guardrail uses dynamic blocks. Paste it with the rules written out.")
    rules: dict[str, Rule] = {}

    def add(rule: Rule) -> None:
        if rule.key in rules:
            raise InputError(f"{rule.name} is in the guardrail twice.")
        rules[rule.key] = Rule(**{**rule.__dict__, "setting": rule.check(rule.setting)})

    for policy in _blocks(body, "content_policy_config"):
        for b in _blocks(policy, "filters_config"):
            name = unquote(b.get("type"), "A content filter's type")
            if name not in CONTENT_TYPES:
                raise InputError(f"{name} is not a Bedrock content filter.")
            for side in ("INPUT", "OUTPUT"):
                attr = f"{side.lower()}_strength"
                level = unquote(b.get(attr), f"{name} {attr}")
                enabled = str(b.get(f"{side.lower()}_enabled", "true")).lower() == "true"
                acts = unquote(b.get(f"{side.lower()}_action", '"BLOCK"'), f"{name} {side.lower()}_action") == "BLOCK"
                locked = "" if enabled and acts else "set to detect only, or switched off"
                if side == "OUTPUT" and name == "PROMPT_ATTACK":
                    locked = "this filter only reads the question"
                setting = Setting(level=level if enabled and acts else "NONE")
                add(Rule(f"content:{name}:{side.lower()}", "content", name, setting, side, locked, _lines(b)))
    for policy in _blocks(body, "topic_policy_config"):
        for b in _blocks(policy, "topics_config"):
            name = unquote(b.get("name"), "A topic's name")
            add(Rule(f"topic:{name}", "topic", name, Setting(level="ON"), lines=_lines(b)))
    for policy in _blocks(body, "word_policy_config"):
        for b in _blocks(policy, "words_config"):
            name = unquote(b.get("text"), "A blocked word's text")
            _side_actions(b, "BLOCK", f"The word {name}")
            add(Rule(f"word:{name}", "word", name, Setting(level="ON"), lines=_lines(b)))
        for b in _blocks(policy, "managed_word_lists_config"):
            name = unquote(b.get("type"), "A word list's type")
            _side_actions(b, "BLOCK", f"The word list {name}")
            add(Rule(f"wordlist:{name}", "wordlist", name, Setting(level="ON"), lines=_lines(b)))
    for policy in _blocks(body, "sensitive_information_policy_config"):
        for b in _blocks(policy, "pii_entities_config"):
            name = unquote(b.get("type"), "A PII entity's type")
            action = unquote(b.get("action"), f"{name} action")
            _side_actions(b, action, name)
            add(Rule(f"pii:{name}", "pii", name, Setting(level=action), lines=_lines(b)))
        for b in _blocks(policy, "regexes_config"):
            name = unquote(b.get("name"), "A regex's name")
            action = unquote(b.get("action"), f"{name} action")
            _side_actions(b, action, name)
            setting = Setting(level=action, pattern=unquote(b.get("pattern"), f"{name} pattern"))
            add(Rule(f"regex:{name}", "regex", name, setting, lines=_lines(b)))
    for policy in _blocks(body, "contextual_grounding_policy_config"):
        for b in _blocks(policy, "filters_config"):
            name = unquote(b.get("type"), "A grounding filter's type")
            raw = b.get("threshold")
            if isinstance(raw, bool) or not isinstance(raw, int | float):
                raise InputError(f"{name} threshold has to be a plain number.")
            add(Rule(f"grounding:{name}", "grounding", name, Setting(threshold=float(raw)), "OUTPUT", lines=_lines(b)))
    if not rules:
        raise InputError("The guardrail has no rules to tune.")
    if len(rules) > 150:
        raise InputError("The guardrail has more than 150 rules, which is more than this demo reads.")
    return label, unquote(body.get("name"), "The guardrail's name"), _lines(body), rules, notes
