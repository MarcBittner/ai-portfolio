"""Minimal MCP server (JSON-RPC 2.0 over HTTP) that exposes People data by role."""

from __future__ import annotations

from . import agents, data, store

ROLES = ("people_ops", "hiring_manager", "leadership")
HIDDEN = {"people_ops": set(), "hiring_manager": {"salary_expectation", "performance_rating", "reason"}, "leadership": None}
DENIED = -32001


def _view(row: dict, role: str) -> dict:
    return {k: v for k, v in row.items() if k not in HIDDEN[role]}


def _need_rows(role: str) -> None:
    if HIDDEN[role] is None:
        raise PermissionError("leadership sees aggregates only; use okr_dashboard")


def t_candidates(role: str, a: dict) -> object:
    _need_rows(role)
    return [_view({k: c[k] for k in ("id", "name", "skills", "years", "decision", "salary_expectation", "interview_notes")}, role) for c in data.CANDIDATES]


def t_employees(role: str, a: dict) -> object:
    _need_rows(role)
    team = a.get("team")
    return [_view({k: e[k] for k in ("id", "name", "team", "start", "performance_rating", "academy_course")}, role) for e in store.employees if not team or e["team"] == team]


def t_stale(role: str, a: dict) -> object:
    issues = agents.record_issues()
    if HIDDEN[role] is None:
        return {"count": len(issues), "by_kind": {k: sum(i["kind"] == k for i in issues) for k in sorted({i["kind"] for i in issues})}}
    return issues


def t_okr(role: str, a: dict) -> object:
    issues = agents.record_issues()
    hired = sum(c["decision"] == "hired" for c in data.CANDIDATES)
    return {"headcount": len(store.employees), "by_team": {t: sum(e["team"] == t for e in store.employees) for t in sorted({e["team"] for e in store.employees})},
            "hiring_funnel": {"screened": len(data.CANDIDATES), "advanced": sum(agents.screen(c["id"])["advance"] for c in data.CANDIDATES), "hired": hired},
            "records_current_pct": round(100 * (1 - len({i["employee"] for i in issues}) / len(store.employees)), 1),
            "onboarding_open": sum(1 for p in store.onboarding.values() if len(p["done"]) < len(p["day_offsets"]))}


TOOLS = {
    "list_candidates": (t_candidates, "Candidates with CV facts and decisions. Salary expectation is people_ops only; leadership is refused.", {}),
    "list_employees": (t_employees, "Employees by team. Ratings are people_ops only; leadership is refused.", {"team": {"type": "string"}}),
    "record_issues": (t_stale, "Outdated, incomplete or mismatched records, with the proposed fix. Leadership gets counts.", {}),
    "okr_dashboard": (t_okr, "Aggregate numbers for an OKR dashboard: headcount, funnel, records current, onboarding open. Safe for every role.", {}),
}


def handle(msg: dict, role: str) -> dict | None:
    mid = msg.get("id")
    method = msg.get("method")

    def ok(result: object) -> dict:
        return {"jsonrpc": "2.0", "id": mid, "result": result}

    def err(code: int, text: str) -> dict:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": text}}

    if role not in ROLES:
        return err(DENIED, f"unknown role {role!r}")
    if method == "initialize":
        return ok({"protocolVersion": "2025-03-26", "capabilities": {"tools": {}}, "serverInfo": {"name": "people-ops-hub", "version": "0.1.0"}})
    if method == "notifications/initialized":
        return None
    if method == "tools/list":
        return ok({"tools": [{"name": n, "description": d, "inputSchema": {"type": "object", "properties": p}} for n, (_, d, p) in TOOLS.items()]})
    if method == "tools/call":
        params = msg.get("params") or {}
        name = params.get("name")
        if name not in TOOLS:
            return err(-32602, f"unknown tool {name!r}")
        try:
            result = TOOLS[name][0](role, params.get("arguments") or {})
        except PermissionError as exc:
            store.log(f"mcp:{role}", "denied", f"{name}: {exc}")
            return err(DENIED, str(exc))
        store.log(f"mcp:{role}", "tool", name)
        return ok({"content": [{"type": "text", "text": str(result)}], "structuredContent": {"result": result}, "isError": False})
    return err(-32601, f"method not found: {method}")
