def transform(rows, api):
    return [{"campaign_id": r["campaign_id"], "date": r["date"], "spend_usd": round(r["cost_micros"] / 1_000_000, 2)} for r in rows]
