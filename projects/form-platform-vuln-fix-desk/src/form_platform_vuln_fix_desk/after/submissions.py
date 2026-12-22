def get_submission(db, tenant_id, submission_id):
    row = db.execute(
        "SELECT id, tenant_id, respondent, answers FROM submissions WHERE id = ? AND tenant_id = ?",
        (submission_id, tenant_id),
    ).fetchone()
    return dict(row) if row else None
