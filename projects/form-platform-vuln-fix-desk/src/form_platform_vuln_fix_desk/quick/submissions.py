def get_submission(db, tenant_id, submission_id):
    row = db.execute(
        "SELECT id, tenant_id, respondent, answers FROM submissions WHERE id = ?",
        (submission_id,),
    ).fetchone()
    if not row:
        return None
    found = dict(row)
    if found["tenant_id"] != tenant_id:
        found["respondent"] = "[hidden]"
    return found
