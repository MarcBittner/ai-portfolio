"""Verdict rules. Code decides; every point of score is a named fact with its evidence."""

MAL, BEN, ESC = "malicious", "benign", "needs_analyst"
MAL_AT, BEN_BELOW = 60, 30

# (feature, test, points, wording). Points are negative for mitigating facts.
RULES = [
    ("fail_count", lambda v: v is not None and v >= 20, 25, "{v} failed logons in under 15 minutes"),
    ("success_after_fail", lambda v: v is True, 20, "a successful logon followed the failures"),
    ("src_external", lambda v: v is True, 10, "source address is outside the corporate ranges"),
    ("priv_group_add", lambda v: v is True, 40, "account added to Domain Admins right after"),
    ("approved_scanner", lambda v: v is True, -45, "source is the approved vulnerability scanner"),
    ("shadow_delete", lambda v: v is True, 30, "shadow copies deleted"),
    ("office_spawns_shell", lambda v: v is True, 30, "an Office process launched an encoded shell"),
    ("mass_rename", lambda v: v >= 500, 35, "{v} files renamed in 90 seconds"),
    ("backup_parent", lambda v: v is True, -30, "run by the backup agent"),
    ("change_ticket", lambda v: v is True, -35, "a change ticket and maintenance window cover it"),
    ("dns_entropy", lambda v: v is not None and v >= 3.8, 25, "query labels look random (entropy {v})"),
    ("beacon_cv", lambda v: v is not None and v <= 0.15, 35, "queries arrive at a fixed interval (variation {v})"),
    ("rare_domain", lambda v: v is True, 10, "domain is not in the known-good list"),
    ("known_cdn", lambda v: v is True, -45, "domain is a known content network"),
    ("upload_mb", lambda v: v >= 1000, 25, "{v} MB uploaded"),
    ("unsanctioned_dest", lambda v: v is True, 15, "destination is not a sanctioned file service"),
    ("leaver", lambda v: v is True, 25, "the user has given notice"),
    ("vpn_pool_login", lambda v: v is True, -45, "second login came from the VPN address pool"),
    ("rdp_fanout", lambda v: v >= 6, 65, "remote desktop to {v} servers in minutes"),
    ("injection_text", lambda v: v is True, 30, "a log field tries to instruct the analyst; counted as evidence"),
]


def score(f: dict) -> tuple[int, list[dict]]:
    facts, total = [], 0
    for name, test, pts, words in RULES:
        v = f.get(name)
        if v is None or not test(v):
            continue
        total += pts
        facts.append({"id": name, "points": pts, "text": words.format(v=v)})
    return total, facts


def verdict(total: int, f: dict) -> str:
    if f.get("change_ticket") is None and f.get("backup_parent") and f.get("shadow_delete") and total < MAL_AT:
        return ESC
    if total >= MAL_AT:
        return MAL
    if total < BEN_BELOW:
        return BEN
    return ESC


def missing(f: dict) -> list[str]:
    """Features the rules rely on that came back empty: a sign the log parser changed."""
    return [k for k in ("change_ticket",) if f.get(k) is None and (f.get("backup_parent") or f.get("approved_scanner"))]
