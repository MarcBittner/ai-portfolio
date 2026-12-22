def search_submissions(db, tenant_id, term):
    literal = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    rows = db.execute(
        "SELECT id, tenant_id, respondent FROM submissions "
        "WHERE tenant_id = ? AND respondent LIKE ? ESCAPE '\\' ORDER BY id",
        (tenant_id, f"%{literal}%"),
    ).fetchall()
    return [dict(r) for r in rows]
