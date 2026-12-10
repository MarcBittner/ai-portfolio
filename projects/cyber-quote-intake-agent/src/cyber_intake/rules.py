"""Appetite, authority and price. Plain code: the model has no say here."""

CONTROLS = {"mfa": "MFA on remote access", "backups": "offline backups",
            "edr": "endpoint detection"}
AGENT_MAX_LIMIT = 3_000_000
REQUIRED = ("revenue_usd", "limit_usd", *CONTROLS)


def reasons_to_stop(claims: dict, scan: dict, cross_check: bool = True) -> list[dict]:
    stops = []
    missing = [f for f in REQUIRED if claims.get(f) is None]
    if missing:
        stops.append({"code": "missing_facts",
                      "text": "The email does not say: " + ", ".join(
                          CONTROLS.get(f, f.replace("_usd", "")) for f in missing)})
    if cross_check:
        seen = {"mfa": bool(scan["mfa_remote"]) and not scan["open_rdp"],
                "backups": bool(scan["offline_backups"]), "edr": bool(scan["edr"])}
        for key, label in CONTROLS.items():
            if claims.get(key) is True and not seen[key]:
                extra = " (remote desktop is open to the internet)" if (
                    key == "mfa" and scan["open_rdp"]) else ""
                stops.append({"code": f"conflict_{key}",
                              "text": f"Broker claims {label}; the scan does not find it{extra}"})
    if (claims.get("limit_usd") or 0) > AGENT_MAX_LIMIT:
        stops.append({"code": "over_authority",
                      "text": f"Limit ${claims['limit_usd']:,} is above the agent's "
                              f"${AGENT_MAX_LIMIT:,} authority"})
    return stops


def price(revenue_usd: int, limit_usd: int, mfa: bool, backups: bool, edr: bool,
          prior_claims: int) -> dict:
    base = 1200 + revenue_usd // 2000 + limit_usd // 500
    loads = []
    for on, pct, why in ((mfa, 35, "no MFA on remote access"),
                         (backups, 20, "no offline backups"),
                         (edr, 15, "no endpoint detection"),
                         (not prior_claims, 25, "prior claim")):
        if not on:
            loads.append({"why": why, "pct": pct})
    total = base * (100 + sum(x["pct"] for x in loads)) // 100
    return {"base_usd": base, "loadings": loads, "premium_usd": total}
