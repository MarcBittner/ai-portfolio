def transform(rows, api):
    names = api.campaign_names(sorted({r["campaign_id"] for r in rows}))
    return [{"campaign_id": r["campaign_id"], "date": r["date"], "spend_usd": r["actual_cost"], "campaign_name": names[r["campaign_id"]]} for r in rows]
