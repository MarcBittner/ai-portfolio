"""Reads a pasted ticket into catalog fields. A model may propose them; only catalog values are accepted."""

import json
import os
import re
import urllib.request

from .catalog import CLOUDS, DATA_CLASSES, ENVS, ITEMS, LEVELS, TEAMS

ALLOWED = {"team": TEAMS, "item": ITEMS, "cloud": CLOUDS, "env": ENVS, "data_class": DATA_CLASSES, "level": LEVELS}
WORDS = {
    "team": {"claims": r"claim", "policy": r"polic(y|ies)", "billing": r"billing|premium", "broker": r"broker"},
    "item": {"access": r"access|permission|role\b", "service": r"service|container|deploy|api\b",
             "storage": r"bucket|storage|blob"},
    "cloud": {"azure": r"azure|entra|blob", "gcp": r"gcp|google|bigquery", "aws": r"aws|s3\b|ecs"},
    "env": {"prod": r"prod", "test": r"\btest|staging|uat", "dev": r"\bdev"},
    "data_class": {"pci": r"\bpci|card", "sox": r"\bsox|ledger|financial"},
    "level": {"admin": r"admin|owner|full access", "write": r"write|edit|upload", "read": r"read|view"},
}


def rules(text: str) -> dict:
    low = text.lower()
    found = {}
    for field, options in WORDS.items():
        for value, pattern in options.items():
            if re.search(pattern, low):
                found[field] = value
                break
    return found


def _model(text: str, url: str) -> dict:
    options = {k: list(v) for k, v in ALLOWED.items()}
    prompt = f"Return only JSON with keys {options} (omit unknown ones) for this platform request:\n{text}"
    body = json.dumps({"model": os.environ.get("LLM_MODEL", "default"),
                       "messages": [{"role": "user", "content": prompt}]}).encode()
    req = urllib.request.Request(url.rstrip("/") + "/v1/chat/completions", body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=12) as res:
        answer = json.load(res)["choices"][0]["message"]["content"]
    data = json.loads(answer[answer.index("{"): answer.rindex("}") + 1])
    return {k: v for k, v in data.items() if k in ALLOWED and isinstance(v, str) and v in ALLOWED[k]}


def read(text: str) -> tuple[dict, str]:
    url = os.environ.get("LLM_GATEWAY_URL")
    if url:
        try:
            found = _model(text, url)
            if found:
                return found, "language model, checked against the catalog"
        except (OSError, ValueError, KeyError, IndexError, TypeError):
            pass
    return rules(text), "keyword rules"
