from datetime import datetime, timedelta


def transform(rows, api):
    offset = timedelta(hours=api.account_utc_offset())
    return [{"campaign_id": r["campaign_id"], "date": (datetime.fromisoformat(r["hour_utc"]) + offset).date().isoformat(), "spend_usd": r["ad_cost"]} for r in rows]
