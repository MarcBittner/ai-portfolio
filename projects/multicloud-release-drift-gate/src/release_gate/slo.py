"""Multiwindow burn-rate alerts (Google SRE workbook, "Alerting on SLOs")."""

TARGET = 99.9
RESTORE_MAX_AGE_DAYS = 90


def burn_rate(error_ratio, target=TARGET):
    return error_ratio / (1 - target / 100)


def assess(ratios, target=TARGET):
    burn = {w: round(burn_rate(r, target), 1) for w, r in ratios.items()}
    fast = burn["1h"] > 14.4 and burn["5m"] > 14.4
    slow = burn["6h"] > 6 and burn["30m"] > 6
    return {"target": target, "burn": burn, "alert": "page" if fast else "ticket" if slow else "ok"}
