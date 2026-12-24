"""Join source records into customers. Sure rules join by themselves; doubtful pairs wait for a person."""
from __future__ import annotations

from itertools import combinations


def key(r: dict) -> str:
    return f"{r['source']}:{r['source_id']}"


def surname(r: dict) -> str:
    return (r["last_name"] or "").lower()


def rule_for(a: dict, b: dict) -> tuple[str, str] | None:
    """('join' | 'ask', why) for a pair of records, or None."""
    if a["source"] == "Adobe" or b["source"] == "Adobe":
        web, other = (a, b) if a["source"] == "Adobe" else (b, a)
        if other["source"] != "Adobe" and web["email_sha256"] and web["email_sha256"] == other["email_sha256"]:
            return "join", "signed in on the website with this email"
        return None
    if a["crm_id"] == b["source_id"] and b["source"] == "Salesforce":
        return "join", "HubSpot carries the Salesforce id"
    if b["crm_id"] == a["source_id"] and a["source"] == "Salesforce":
        return "join", "HubSpot carries the Salesforce id"
    same_surname = surname(a) == surname(b)
    if a["email"] == b["email"]:
        return ("join", "same email") if same_surname else ("ask", "same email, different surname")
    if a["phone"] and a["phone"] == b["phone"]:
        return ("join", "same phone and surname") if same_surname else ("ask", "same phone, different surname")
    return None


def resolve(records: list[dict], decisions: dict[str, bool]) -> tuple[list[dict], list[dict]]:
    parent = {key(r): key(r) for r in records}

    def find(k: str) -> str:
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k

    joined: dict[str, list[str]] = {}
    doubtful = []

    def union(a: dict, b: dict, why: str) -> None:
        parent[find(key(a))] = find(key(b))
        for k in (key(a), key(b)):
            joined.setdefault(k, []).append(why)

    web_matches: dict[str, tuple[dict, dict, str]] = {}
    for a, b in combinations(records, 2):
        found = rule_for(a, b)
        if not found:
            continue
        action, why = found
        if "Adobe" in (a["source"], b["source"]):
            # A visitor joins one record only, so a shared mailbox cannot merge two people through a sign-in.
            web, other = (a, b) if a["source"] == "Adobe" else (b, a)
            best = web_matches.get(web["source_id"])
            if not best or (other["source"] == "Salesforce" and best[1]["source"] != "Salesforce"):
                web_matches[web["source_id"]] = (web, other, why)
        elif action == "join":
            union(a, b, why)
        else:
            doubtful.append((a, b, why))
    for web, other, why in web_matches.values():
        union(web, other, why)

    # One question per pair of customers, not one per pair of their records.
    sure = {k: find(k) for k in parent}
    asks, seen = [], set()
    for a, b, why in doubtful:
        groups_pair = frozenset((sure[key(a)], sure[key(b)]))
        if len(groups_pair) == 1 or groups_pair in seen:
            continue
        seen.add(groups_pair)
        pair = "|".join(sorted([key(a), key(b)]))
        asks.append({"pair": pair, "why": why, "a": a, "b": b, "decision": decisions.get(pair)})
        if decisions.get(pair):
            union(a, b, "a person said these are one customer")

    groups: dict[str, list[dict]] = {}
    for r in records:
        groups.setdefault(find(key(r)), []).append({**r, "rules": sorted(set(joined.get(key(r), [])))})

    order = {"Salesforce": 0, "HubSpot": 1, "Adobe": 2}
    customers = []
    for members in groups.values():
        members.sort(key=lambda r: (order[r["source"]], r["source_id"]))
        lead = members[0]
        consents = [m["email_opt_in"] for m in members if m["email_opt_in"] is not None]
        customers.append({
            "id": key(lead),
            "name": f"{lead['first_name']} {lead['last_name']}" if lead["first_name"] else "Unknown web visitor",
            "email": lead["email"],
            "tier": next((m["loyalty_tier"] for m in members if m["loyalty_tier"]), None),
            # One opt-out anywhere wins.
            "email_ok": bool(consents) and all(consents),
            "sources": sorted({m["source"] for m in members}, key=order.get),
            "hits": sum(m["hits"] for m in members),
            "records": members,
        })
    customers.sort(key=lambda c: (c["name"] == "Unknown web visitor", -len(c["records"]), c["name"]))
    return customers, asks
