from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import engine, llm, suggest
from .data import ALERTS, LEGACY_RULES

app = FastAPI(title="alert-rule-migration-desk")
INDEX = Path(__file__).parent / "static" / "index.html"


class State(BaseModel):
    # rule id -> slot -> approved pattern. Held by the browser, re-validated on every request.
    fixes: dict[str, dict[str, str]] = Field(default_factory=dict)


class Ask(State):
    rule_id: str
    bad: bool = False


def migration(fixes: dict[str, dict[str, str]]) -> dict:
    rules = []
    for r in LEGACY_RULES:
        try:
            policy = engine.build_policy(r, fixes.get(r["id"], {}))
        except ValueError as e:
            raise HTTPException(400, f"{r['id']}: {e}") from e
        cmp = engine.compare(r, policy)
        rules.append(
            {
                "legacy": r,
                "policy": policy,
                "compare": cmp,
                "ticket": engine.ticket(policy, cmp["new_incidents"][0]) if cmp["new_incidents"] else None,
            }
        )
    waves = []
    for n in sorted({r["wave"] for r in LEGACY_RULES}):
        members = [x for x in rules if x["legacy"]["wave"] == n]
        blockers = [
            {
                "rule": x["legacy"]["id"],
                "owner": x["legacy"]["owner"],
                "missed": len(x["compare"]["missed"]),
                "extra": len(x["compare"]["extra"]),
                "same": x["compare"]["same"],
                "total": x["compare"]["total"],
            }
            for x in members
            if not x["compare"]["parity"]
        ]
        earlier_held = any(w["status"] != "GO" for w in waves)
        status = "HOLD" if blockers else ("WAITING" if earlier_held else "GO")
        waves.append({"wave": n, "status": status, "blockers": blockers, "rules": [x["legacy"]["id"] for x in members]})
    return {"rules": rules, "waves": waves, "update": status_update(rules, waves), "model_enabled": llm.enabled()}


def status_update(rules: list[dict], waves: list[dict]) -> str:
    done = sum(x["compare"]["parity"] for x in rules)
    same = sum(x["compare"]["same"] for x in rules)
    total = sum(x["compare"]["total"] for x in rules)
    lines = [
        f"Migration status: {done} of {len(rules)} rules proven on replay; "
        f"{same} of {total} historical incidents reproduced exactly."
    ]
    for w in waves:
        line = f"Wave {w['wave']} ({', '.join(w['rules'])}): {w['status']}."
        for b in w["blockers"]:
            line += (
                f" {b['rule']} would miss {b['missed']} alert{'' if b['missed'] == 1 else 's'} and add {b['extra']}; owner: {b['owner']}."
            )
        if w["status"] == "WAITING":
            line += " Ready, waiting for the earlier wave."
        lines.append(line)
    return "\n".join(lines)


@app.get("/health")
def health() -> dict:
    return {"ok": True, "rules": len(LEGACY_RULES), "alerts": len(ALERTS)}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(INDEX)


@app.get("/api/alerts")
def alerts() -> list[dict]:
    return ALERTS


@app.post("/api/migration")
def post_migration(state: State) -> dict:
    return migration(state.fixes)


@app.post("/api/suggest")
def post_suggest(ask: Ask, request: Request) -> dict:
    try:
        rule = engine.rule_by_id(ask.rule_id)
    except KeyError as e:
        raise HTTPException(404, "no such rule") from e
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    try:
        return suggest.suggest(rule, ask.fixes.get(ask.rule_id, {}), visitor, ask.bad)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
