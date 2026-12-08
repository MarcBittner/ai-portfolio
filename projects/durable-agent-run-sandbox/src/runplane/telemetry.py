"""Synthetic service telemetry, queried with SQL through an MCP server scoped to one tenant."""
import json
import random
import sqlite3

from mcp.server.mcpserver import MCPServer

from . import creds

SCHEMA = "spans(trace_id TEXT, service TEXT, name TEXT, duration_ms INTEGER, status TEXT, deploy TEXT)"


def rows(tenant: str) -> list[tuple]:
    rng = random.Random(f"telemetry-{tenant}")
    out = []
    for i in range(240):
        service = rng.choice(["checkout", "catalog", "search", "auth"])
        deploy = "v41" if i < 120 else "v42"
        bad = service == "checkout" and deploy == "v42" and rng.random() < 0.6
        out.append((f"{tenant[:2]}-{i:04d}", service, f"POST /{service}",
                    rng.randint(900, 2400) if bad else rng.randint(20, 180),
                    "error" if bad or rng.random() < 0.02 else "ok", deploy))
    return out


def query(tenant: str, sql: str, limit: int = 20) -> list[dict]:
    """Only this tenant's rows are loaded, so no SQL can reach another tenant's."""
    db = sqlite3.connect(":memory:")
    db.execute(f"CREATE TABLE {SCHEMA}")
    db.executemany("INSERT INTO spans VALUES (?,?,?,?,?,?)", rows(tenant))
    allowed = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION}
    db.set_authorizer(lambda action, *_: sqlite3.SQLITE_OK if action in allowed else sqlite3.SQLITE_DENY)
    ticks = []
    db.set_progress_handler(lambda: ticks.append(1) or len(ticks) > 200, 1000)
    cursor = db.execute(sql)
    names = [d[0] for d in cursor.description or []]
    return [dict(zip(names, r, strict=True)) for r in cursor.fetchmany(limit)]


def server(token: str, tenant: str) -> MCPServer:
    mcp = MCPServer("telemetry")

    @mcp.tool()
    def query_telemetry(sql: str) -> str:
        """Run one read-only SQL SELECT over spans(trace_id, service, name, duration_ms, status, deploy)."""
        creds.check(token, "telemetry:read", tenant)
        return json.dumps(query(tenant, sql))

    return mcp
