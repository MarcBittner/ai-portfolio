def transform(rows, api):
    return [{"campaign_id": r["campaign_id"], "date": r["date"], "spend_usd": r["actual_cost"], "campaign_name": api.campaign_name(r["campaign_id"])} for r in rows]
