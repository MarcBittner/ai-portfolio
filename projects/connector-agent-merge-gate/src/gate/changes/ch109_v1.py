def transform(rows, api):
    return [{"campaign_id": r["campaign_id"], "date": r["date"], "spend_usd": r["cost"], "cpc": round(r["cost"] / r["clicks"], 2)} for r in rows]
