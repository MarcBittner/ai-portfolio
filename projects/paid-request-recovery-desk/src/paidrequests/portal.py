"""Run the client portal's own project query as each client, and compare with who really asked for the work."""

from .checks import rows
from .tables import Settings, Tables, load

PORTAL_QUERY = "SELECT project_id FROM projects WHERE account_id = ? AND status != 'cancelled' ORDER BY project_id"


def try_logins(tables: Tables, s: Settings) -> dict:
    db = load(tables)
    logins, leaks, opened, unknown = [], [], 0, []
    for a in rows(db, "SELECT * FROM accounts ORDER BY name"):
        seen = [r["project_id"] for r in db.execute(PORTAL_QUERY, (a["account_id"],))]
        wrong = 0
        for project_id in seen:
            owner = db.execute("""
                SELECT r.account_id, COALESCE(o.name, r.account_id) AS name, p.created_at, r.request_id
                FROM projects p JOIN deals d ON d.deal_id = p.external_ref JOIN requests r ON r.request_id = d.request_id
                LEFT JOIN accounts o ON o.account_id = r.account_id WHERE p.project_id = ?
            """, (project_id,)).fetchone()
            if owner is None:
                unknown.append(project_id)
            elif owner["account_id"] != a["account_id"]:
                wrong += 1
                leaks.append({"project_id": project_id, "opened_by": a["name"], "belongs_to": owner["name"],
                              "since": owner["created_at"], "request_id": owner["request_id"]})
        opened += len(seen)
        logins.append({"client": a["name"], "opens": len(seen), "wrong": wrong})
    return {"logins": len(logins), "opened": opened, "leaks": leaks, "no_request": unknown,
            "clients": sorted(logins, key=lambda x: (-x["wrong"], x["client"])), "query": PORTAL_QUERY, "as_of": s.as_of}
