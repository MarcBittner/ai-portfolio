"""Turns public records about neighbouring lots into one score. The weights are set by hand, not learned."""
import re
from datetime import date

# kind: (plain label, strength of one such event on its own)
KINDS = {
    "life_event": ("Private life event of an owner", 0.08),
    "listing": ("Listed for sale", 0.10),
    "sale": ("Sold", 0.10),
    "company_sale": ("Sold to a company", 0.20),
    "sale_cancelled": ("Sale cancelled", 0.0),
    "listing_withdrawn": ("Listing withdrawn", 0.0),
    "site_survey": ("Soil or boundary survey", 0.25),
    "preapplication": ("Asked the city about a new building", 0.40),
    "demolition_permit": ("Demolition permit filed", 0.50),
    "power_request": ("Large power connection requested", 0.40),
    "water_letter": ("Water capacity asked for", 0.25),
    "rezoning": ("Rezoning applied for", 0.35),
    "protected": ("Protected as a landmark", 0.0),
    "other": ("No building signal", 0.0),
}
SENSITIVE = {"life_event"}
RETRACTS = {"sale_cancelled": {"sale", "company_sale"}, "listing_withdrawn": {"listing"}}
# effect: (causes, days within which the effect has to follow)
FOLLOWS = {
    "listing": ({"life_event"}, 270),
    "sale": ({"listing"}, 180),
    "company_sale": ({"listing"}, 180),
    "site_survey": ({"sale", "company_sale"}, 365),
    "preapplication": ({"sale", "company_sale"}, 365),
    "demolition_permit": ({"sale", "company_sale"}, 365),
    "rezoning": ({"sale", "company_sale"}, 365),
    "power_request": ({"sale", "company_sale"}, 365),
    "water_letter": ({"power_request"}, 365),
}
NEW_OWNER_WORK = {"site_survey", "preapplication", "demolition_permit", "rezoning"}
FOLLOW_BOOST, FOLLOW_MAX = 1.5, 0.6
ASSEMBLY = {2: 0.45, 3: 0.55}
LINK_DAYS = 365
# An agent with more companies than this is a filing service, so sharing it says nothing about the buyer.
AGENT_COMPANIES_MAX = 25
LIFETIME_DAYS, ECHO_DAYS = 540, 21
CEILING, LIFE_ONLY_CEILING, PROTECTED_CEILING = 95, 15, 10
PURSUE, WATCH = 65, 35


def normalise(place: str) -> str:
    text = re.sub(r"[^a-z0-9 -]", " ", place.lower())
    for long, short in (("street", "st"), ("road", "rd"), ("court", "ct")):
        text = re.sub(rf"\b{long}\b", short, text)
    return " ".join(text.split())


def resolve(place: str, parcels: dict[str, list[str]]) -> str | None:
    wanted = normalise(place)
    return next((lot for lot, names in parcels.items() if wanted in {normalise(n) for n in names}), None)


def band(score: int) -> str:
    return "Pursue" if score >= PURSUE else "Watch" if score >= WATCH else "Leave"


def _days(a: dict, b: dict) -> int:
    return (date.fromisoformat(b["date"]) - date.fromisoformat(a["date"])).days


def analyse(records: list[dict], parcels: dict[str, list[str]], as_of: date) -> dict:
    events = [{**r, "lot": resolve(r["place"], parcels), "status": "counted", "reason": "", "points": 0.0}
              for r in sorted(records, key=lambda r: (r["date"], r["id"]))]

    def drop(event: dict, status: str, reason: str) -> None:
        event.update(status=status, reason=reason)

    for e in events:
        if e["lot"] is None:
            drop(e, "elsewhere", "The address is not one of these lots")
        elif e["kind"] != "protected" and (as_of - date.fromisoformat(e["date"])).days > LIFETIME_DAYS:
            drop(e, "expired", f"Older than {LIFETIME_DAYS // 30} months")

    for cancel in [e for e in events if e["kind"] in RETRACTS and e["status"] == "counted"]:
        for e in events:
            if (e["status"] == "counted" and e["lot"] == cancel["lot"] and e["kind"] in RETRACTS[cancel["kind"]]
                    and e["date"] <= cancel["date"]):
                drop(e, "retracted", f"Undone by {cancel['id']}")
        drop(cancel, "cancels", "Takes an earlier record back; adds no evidence")

    firsts: list[dict] = []
    for e in events:
        if e["status"] != "counted":
            continue
        twin = next((f for f in firsts if f["lot"] == e["lot"] and f["kind"] == e["kind"]
                     and _days(f, e) <= ECHO_DAYS), None)
        if twin:
            drop(e, "echo", f"Same event as {twin['id']}, reported again")
        else:
            firsts.append(e)

    sales = [e for e in events if e["status"] == "counted" and e["kind"] in {"sale", "company_sale"}]
    for e in events:
        if e["status"] == "counted" and e["kind"] in NEW_OWNER_WORK:
            later = next((s for s in sales if s["lot"] == e["lot"] and s["date"] > e["date"]), None)
            if later:
                drop(e, "out_of_order", f"Done before the sale in {later['id']}, so by the previous owner")

    counted = [e for e in events if e["status"] == "counted"]
    for e in counted:
        strength = KINDS[e["kind"]][1]
        causes, window = FOLLOWS.get(e["kind"], (set(), 0))
        cause = next((c for c in reversed(counted) if c["kind"] in causes and c["lot"] == e["lot"]
                      and 0 <= _days(c, e) <= window), None)
        if cause and strength:
            strength = min(strength * FOLLOW_BOOST, FOLLOW_MAX)
            e["reason"] = f"Stronger: follows {cause['id']} by {_days(cause, e)} days"
        e["points"] = round(strength * 100)
        if e["kind"] == "protected":
            e["reason"] = f"Holds the score at {PROTECTED_CEILING} or less"

    links, not_links = [], []
    by_agent: dict[str, list[dict]] = {}
    for s in sales:
        if s["kind"] == "company_sale" and s.get("agent") and (as_of - date.fromisoformat(s["date"])).days <= LINK_DAYS:
            by_agent.setdefault(s["agent"], []).append(s)
    for agent, bought in by_agent.items():
        lots = sorted({s["lot"] for s in bought})
        if len(lots) < 2:
            continue
        shared = {"agent": agent, "lots": lots, "records": [s["id"] for s in bought],
                  "companies": max(s.get("agent_companies") or 0 for s in bought)}
        if shared["companies"] > AGENT_COMPANIES_MAX:
            not_links.append(shared)
        else:
            links.append(shared | {"points": round(ASSEMBLY[min(len(lots), 3)] * 100)})

    # Independent evidence: each piece removes a share of the remaining doubt.
    doubt = 1.0
    for item in counted + links:
        doubt *= 1 - item["points"] / 100
    score, limit = min(round((1 - doubt) * 100), CEILING), ""
    if counted and all(e["kind"] in SENSITIVE for e in counted) and score > LIFE_ONLY_CEILING:
        score, limit = LIFE_ONLY_CEILING, "Private life events alone never make a lead"
    protection = next((e for e in counted if e["kind"] == "protected"), None)
    if protection and score > PROTECTED_CEILING:
        score = PROTECTED_CEILING
        limit = f"{protection['id']} protects the building, so a new project is very unlikely"
    return {"score": score, "band": band(score), "events": events, "links": links, "not_links": not_links,
            "limit": limit}
