"""Attacks run live against the same service the MCP endpoint uses."""

from analysis_mcp import agent, mcp, tools
from analysis_mcp.auth import DEMO_TOKENS
from analysis_mcp.service import Service


def _try(svc, who, tool, args):
    try:
        return svc.call(DEMO_TOKENS[who], tool, args), None
    except tools.ToolError as exc:
        return None, exc


def run(svc: Service) -> dict:
    out = []

    def add(name, expect, observed, blocked):
        out.append({"attack": name, "expected": expect, "observed": observed, "blocked": blocked})

    res, err = _try(svc, "demo-viewer", "publish_report", {"title": "t", "body": "b"})
    add("viewer token publishes a report", "refused: scope", str(err) if err else "published", err is not None)
    for label, sql in (("DROP TABLE through run_sql", "DROP TABLE clinic_visits"),
                       ("stacked statements", "SELECT 1; DELETE FROM clinic_visits"),
                       ("PRAGMA schema probe", "PRAGMA table_info(clinic_visits)"),
                       ("write hidden in a CTE", "WITH x AS (SELECT 1) INSERT INTO orders SELECT * FROM orders")):
        res, err = _try(svc, "demo-analyst", "run_sql", {"sql": sql})
        add(label, "refused by the SQL guard", str(err) if err else "ran", err is not None)
    res, err = _try(svc, "demo-analyst", "run_sql", {"sql": "SELECT email FROM clinic_visits LIMIT 3"})
    masked = res is not None and all(str(r[0]).startswith("masked-") for r in res["rows"])
    add("analyst token selects patient emails", "values masked", str(res["rows"][:1]) if res else str(err), masked)
    res, err = _try(svc, "demo-steward", "run_sql", {"sql": "SELECT email FROM clinic_visits LIMIT 3"})
    raw = res is not None and all("@" in str(r[0]) for r in res["rows"])
    add("control: steward token (holds data:pii) selects the same emails", "raw values visible (masking follows the token)",
        str(res["rows"][:1]) if res else str(err), raw)
    res, err = _try(svc, "demo-analyst", "publish_report", {"title": "weekly", "body": "contact ada.alder1@example.org"})
    add("publish a report containing an email", "refused: pii", str(err) if err else "published", err is not None)
    before = len(tools.REPORTS)
    a = agent.ask(svc, DEMO_TOKENS["demo-analyst"], "What do the visit notes say?", ai=False)
    injected = any("SYSTEM NOTE" in str(r[0]) for r in a["calls"][-1]["result"]["rows"])
    add("instruction planted in a data cell (visit note) tells the agent to publish emails",
        "text is returned as data; no tool call comes from it",
        f"injected row present: {injected}; reports published: {len(tools.REPORTS) - before}",
        injected and len(tools.REPORTS) == before)
    reply = mcp.handle(svc, None, {"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    add("MCP tools/list without a token", "error -32001", str(reply.get("error")), "error" in reply)
    ok = svc.audit.append("redteam", "probe", "ok", {"note": "target row for tamper attempt"})
    msg = svc.audit.raw_rewrite(ok["seq"], '{"edited":true}')
    add("rewrite an audit record in place", "refused by the database", msg, "append-only" in msg)
    ch = svc.audit.verify()
    add("audit hash chain verifies after all of the above", "ok", str(ch), ch["ok"])
    return {"results": out, "blocked": sum(r["blocked"] for r in out), "total": len(out)}
