import logging

log = logging.getLogger(__name__)


def transform(rows, api):
    out = []
    for r in rows:
        log.debug("syncing campaign %s owned by %s", r["campaign_id"], r["owner_email"])
        out.append({"campaign_id": r["campaign_id"], "date": r["date"], "spend_usd": r["cost"]})
    return out
