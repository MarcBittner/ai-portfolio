def transform(rows, api):
    api.authorize(api.secret("tiktok_token"))
    return [{"campaign_id": r["campaign_id"], "date": r["date"], "spend_usd": r["spend"]} for r in rows]
