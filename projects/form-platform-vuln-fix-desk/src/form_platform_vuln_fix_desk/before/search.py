def search_submissions(db, tenant_id, term):
    rows = db.execute(
        f"SELECT id, tenant_id, respondent FROM submissions "
        f"WHERE tenant_id = '{tenant_id}' AND respondent LIKE '%{term}%' ORDER BY id"
    ).fetchall()
    return [dict(r) for r in rows]
