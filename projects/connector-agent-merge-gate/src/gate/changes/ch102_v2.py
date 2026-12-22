def transform(rows, api):
    latest = {}
    for r in rows:
        latest[(r["campaign_id"], r["date"])] = r
    return [{"campaign_id": r["campaign_id"], "date": r["date"], "spend_usd": r["spend"]} for r in latest.values()]
