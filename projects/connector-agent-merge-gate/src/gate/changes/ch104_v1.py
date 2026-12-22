API_TOKEN = "tt_live_9f2c41d7a8b3e650"


def transform(rows, api):
    api.authorize(API_TOKEN)
    return [{"campaign_id": r["campaign_id"], "date": r["date"], "spend_usd": r["spend"]} for r in rows]
