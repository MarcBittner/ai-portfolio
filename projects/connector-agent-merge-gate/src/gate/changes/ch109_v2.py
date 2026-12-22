def transform(rows, api):
    return [{"campaign_id": r["campaign_id"], "date": r["date"], "spend_usd": r["cost"], "cpc": round(r["cost"] / r["clicks"], 2) if r.get("clicks") else None} for r in rows]
