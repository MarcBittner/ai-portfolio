"""A developer describes an app; a model drafts the tables. The draft is used only if it builds inside the sandbox."""

from __future__ import annotations

import json
import os
import re
import sqlite3
import urllib.error
import urllib.request
from dataclasses import dataclass

from .engine import AppDatabase

SYSTEM = ("You design SQLite schemas for small community apps. Reply with SQL only: two or three CREATE TABLE statements, "
          "each ending with a semicolon. Short column lists. No comments, no explanation.")
MAX_TOKENS = 220
TIMEOUT = 60
MAX_STATEMENTS = 8

TEMPLATES = {
    ("game", "trivia", "score", "quiz", "leaderboard"): [
        "CREATE TABLE players (id INTEGER PRIMARY KEY, username TEXT NOT NULL UNIQUE, joined_at TEXT)",
        "CREATE TABLE scores (id INTEGER PRIMARY KEY, player_id INTEGER NOT NULL, points INTEGER NOT NULL, played_at TEXT)",
        "CREATE INDEX scores_by_points ON scores (points DESC)"],
    ("poll", "vote", "survey", "predict"): [
        "CREATE TABLE polls (id INTEGER PRIMARY KEY, question TEXT NOT NULL, closes_at TEXT)",
        "CREATE TABLE votes (id INTEGER PRIMARY KEY, poll_id INTEGER NOT NULL, voter TEXT NOT NULL, choice TEXT NOT NULL, UNIQUE (poll_id, voter))"],
}
DEFAULT_TEMPLATE = [
    "CREATE TABLE members (id INTEGER PRIMARY KEY, username TEXT NOT NULL UNIQUE, joined_at TEXT)",
    "CREATE TABLE entries (id INTEGER PRIMARY KEY, member_id INTEGER NOT NULL, title TEXT NOT NULL, created_at TEXT)",
    "CREATE INDEX entries_by_member ON entries (member_id)"]


@dataclass
class Schema:
    statements: list[str]
    source: str
    label: str


def template(description: str) -> list[str]:
    low = description.lower()
    for words, statements in TEMPLATES.items():
        if any(w in low for w in words):
            return statements
    return DEFAULT_TEMPLATE


def statements_from(reply: str) -> list[str]:
    """Complete CREATE TABLE / CREATE INDEX statements only; anything else, or a cut-off tail, is dropped."""
    text = re.sub(r"```[a-zA-Z]*", "", reply)
    text = re.sub(r"--[^\n]*", "", text)
    out, buf = [], ""
    for ch in text:
        buf += ch
        if ch == ";" and sqlite3.complete_statement(buf):
            found = re.search(r"\bCREATE\s+(UNIQUE\s+INDEX|INDEX|TABLE)\b.*", buf, re.I | re.S)
            if found:
                out.append(found.group(0).rstrip(";").strip())
            buf = ""
    return out[:MAX_STATEMENTS]


def builds(statements: list[str]) -> bool:
    if not any(re.match(r"CREATE\s+TABLE", s, re.I) for s in statements):
        return False
    scratch = AppDatabase("scratch", "scratch")
    return all(scratch.execute(s).ok for s in statements)


def _gateway(prompt: str, visitor: str) -> tuple[str, str, str]:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    req = urllib.request.Request(
        url, data=json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}],
                              "max_tokens": MAX_TOKENS}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
        body = json.loads(resp.read())
    return body["choices"][0]["message"]["content"], str(body.get("x_tier", "")), str(body.get("x_label", ""))


def design(description: str, visitor: str = "") -> Schema:
    def fallback(why: str) -> Schema:
        return Schema(template(description), "template", f"{why}: built-in template used")

    if not os.environ.get("LLM_GATEWAY_URL"):
        return fallback("no model configured")
    try:
        reply, tier, label = _gateway(f"App: {description}", visitor)
    except urllib.error.HTTPError as exc:
        return fallback(f"model gateway busy (HTTP {exc.code})")
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return fallback("model gateway unreachable")
    if tier == "offline":
        return fallback("model offline")
    statements = statements_from(reply)
    if not builds(statements):
        return fallback("the model's SQL did not build in the sandbox")
    return Schema(statements, "model", label or tier or "model")
