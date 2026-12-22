def transform(rows, api):
    return [{"campaign_id": r["campaign_id"], "date": r["hour_utc"][:10], "spend_usd": r["ad_cost"]} for r in rows]
