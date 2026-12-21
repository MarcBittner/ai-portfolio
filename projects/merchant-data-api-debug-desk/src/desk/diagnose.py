"""Findings are derived from what the database did (query count, plan text), never from the endpoint's name."""

N_PLUS_ONE_AT = 10


def finding(queries, plan_lines):
    plan_text = " ".join(plan_lines)
    out = []
    if queries >= N_PLUS_ONE_AT:
        out.append({"code": "n_plus_one", "text": f"{queries} queries for one request: a related row is loaded per result row.", "fix": "select_related('merchant') on the queryset: one JOIN, one query."})
    if "SCAN" in plan_text and "USING" not in plan_text:
        out.append({"code": "full_scan", "text": "The plan reads the whole table for a single-merchant filter.", "fix": "Composite index on (merchant_id, ts): the filter and the range become one index search."})
    if not out:
        out.append({"code": "healthy", "text": "One query, and the plan uses an index.", "fix": "Nothing to change."})
    return out
