def transform(rows, api):
    return [{"campaign_id": r["campaign_id"], "date": r["date"], "spend_usd": round(r["cost"] * api.usd_rate(r["currency"]), 2)} for r in rows]
