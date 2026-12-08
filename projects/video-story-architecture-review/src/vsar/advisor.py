"""The advisor's deliverables, computed from verified claims only.

Every number comes from an extracted, cited term; a missing input makes the row say so instead of
assuming a value. Rules decide; the model only phrases the summary (see ``memo``).
"""

import re

AMORTIZE_MONTHS = 24
GOOD = ("found", "approved", "corrected")
VERIFIABLE_CONSENT = ("credit card", "payment card", "signed form", "government id", "video call",
                      "video conference", "knowledge-based", "id check")
INPUTS = ("pilot_customers", "stories_per_month", "story_seconds", "narration_chars", "frames_per_story",
          "render_price", "voice_price", "vision_price", "auth_price", "mau")


def num(s: str | None) -> float | None:
    m = re.search(r"\d[\d,]*(?:\.\d+)?", s or "")
    return float(m.group(0).replace(",", "")) if m else None


def _cite(c: dict) -> dict:
    return {"term": c["term"], "label": c["label"], "value": c.get("value"), "doc": c.get("doc"),
            "page": c.get("page"), "start": c.get("start"), "end": c.get("end"), "doc_title": c.get("doc_title")}


class Facts:
    def __init__(self, claims: list[dict]):
        self.by = {c["term"]: c for c in claims}

    def ok(self, key: str) -> bool:
        return self.by.get(key, {}).get("status") in GOOD

    def n(self, key: str) -> float | None:
        return num(self.by[key]["value"]) if self.ok(key) else None

    def text(self, key: str) -> str | None:
        return self.by[key]["value"] if self.ok(key) else None

    def cites(self, *keys: str) -> list[dict]:
        return [_cite(self.by[k]) for k in keys if self.ok(k)]

    def missing(self, *keys: str) -> list[str]:
        return [self.by[k]["label"] for k in keys if not self.ok(k)]


def _component(name: str, f: Facts, api_per_story: float | None, volume: float, build: str | None,
               hosting: str | None, api_keys: tuple[str, ...]) -> dict:
    row = {"component": name, "cites": f.cites(*api_keys, *(k for k in (build, hosting) if k))}
    gaps = f.missing(*api_keys)
    if api_per_story is None or gaps:
        return {**row, "recommendation": "input missing", "note": "not computed: " + ", ".join(gaps or ["an input"])}
    api_monthly = api_per_story * volume
    row.update(api_per_story=round(api_per_story, 3), api_monthly=round(api_monthly, 2))
    if not (build and hosting and f.ok(build) and f.ok(hosting)):
        return {**row, "custom_monthly": None, "breakeven_stories": None, "recommendation": "buy",
                "note": "No custom-build estimate in the bundle, so the build option is not costed"}
    custom = f.n(build) / AMORTIZE_MONTHS + f.n(hosting)
    breakeven = custom / api_per_story
    row.update(custom_monthly=round(custom, 2), breakeven_stories=round(breakeven))
    if volume < breakeven:
        row.update(recommendation="buy",
                   note=f"The API is cheaper until about {breakeven:,.0f} stories/month "
                        f"({breakeven / max(volume, 1):.1f}x the current volume)")
    else:
        row.update(recommendation="build", note=f"Custom build is cheaper above {breakeven:,.0f} stories/month")
    return row


def cost_model(f: Facts, pilots: float | None = None, stories: float | None = None) -> dict:
    pilots = pilots or f.n("pilot_customers")
    stories = stories or f.n("stories_per_month")
    if pilots is None or stories is None:
        return {"inputs": {}, "rows": [], "note": "pilot count or story volume is not established"}
    volume = pilots * stories
    secs, chars, frames = f.n("story_seconds"), f.n("narration_chars"), f.n("frames_per_story")
    price = {k: f.n(k) for k in ("render_price", "voice_price", "vision_price", "auth_price", "mau")}

    def per(a: float | None, b: float | None, scale: float) -> float | None:
        return None if a is None or b is None else a * b / scale

    rows = [
        _component("Video rendering", f, per(price["render_price"], secs, 60), volume,
                   "render_build", "render_hosting", ("render_price", "story_seconds")),
        _component("Voice narration", f, per(price["voice_price"], chars, 1000), volume,
                   None, None, ("voice_price", "narration_chars")),
        _component("Jersey / athlete recognition", f, per(price["vision_price"], frames, 1000), volume,
                   "vision_build", "vision_hosting", ("vision_price", "frames_per_story")),
    ]
    auth = None if price["auth_price"] is None or price["mau"] is None else price["auth_price"] * price["mau"]
    rows.append({"component": "Sign-in (monthly, per user)", "api_monthly": auth, "recommendation": "buy" if auth else "input missing",
                 "note": "A managed sign-in service; building one is not worth costing at this size",
                 "cites": f.cites("auth_price", "mau")})
    known = [r["api_monthly"] for r in rows if r.get("api_monthly") is not None]
    vision = rows[2]
    claim, hit = f.n("vision_claim"), f.n("clip_correct")
    if hit is not None and claim is not None and vision.get("recommendation") == "buy":
        measured = hit / 40 * 100
        if claim - measured > 5:
            vision["recommendation"] = "buy, conditional"
            vision["condition"] = (f"the vendor claims {claim:.0f}% but {hit:.0f} of 40 pilot clips "
                                   f"({measured:.1f}%) were read correctly; run a labelled evaluation before committing")
            vision["cites"] += f.cites("vision_claim", "clip_correct")
    return {"inputs": {"pilots": pilots, "stories_per_pilot": stories, "stories_per_month": volume,
                       "amortize_months": AMORTIZE_MONTHS},
            "rows": rows, "api_total_monthly": round(sum(known), 2),
            "api_per_story": round(sum(r.get("api_per_story", 0) for r in rows), 3),
            "note": f"Custom builds are spread over {AMORTIZE_MONTHS} months. Vendor prices are list prices from the bundle."}


def privacy_checklist(f: Facts) -> dict:
    items = []

    def add(key: str, law: str, question: str, status: str, why: str, ask: str = ""):
        items.append({"key": key, "law": law, "question": question, "status": status, "why": why,
                      "ask": ask, "cites": f.cites(key)})

    young = f.n("age_range")
    c = f.text("consent_method")
    if c is None:
        add("consent_method", "COPPA", "Is parental consent verifiable?", "unknown", "the notes do not say how consent is collected",
            "Ask how consent is collected.")
    elif any(k in c.lower() for k in VERIFIABLE_CONSENT):
        add("consent_method", "COPPA", "Is parental consent verifiable?", "pass", f"consent is collected by {c}")
    else:
        add("consent_method", "COPPA", "Is parental consent verifiable?", "gap",
            f"consent is collected by {c}; a tick box does not show the adult is the parent",
            "Use a verifiable method such as a signed form, a small card charge or a government-ID check.")
    r = f.text("retention")
    if r is None:
        add("retention", "COPPA", "Is there a fixed retention period?", "unknown", "retention is not stated", "Ask for a retention period.")
    elif re.search(r"\d+\s*(day|week|month|year)", r):
        add("retention", "COPPA", "Is there a fixed retention period?", "pass", f"raw video is kept {r}")
    else:
        add("retention", "COPPA", "Is there a fixed retention period?", "gap", f"raw video is kept {r}: no fixed period",
            "Set a retention period and delete raw video after it.")
    d = f.text("dpa")
    if d is None:
        add("dpa", "COPPA / FERPA", "Are processing agreements in place with vendors that receive clips?", "unknown",
            "not stated", "Ask which vendors have signed agreements.")
    elif d.lower().startswith("none"):
        add("dpa", "COPPA / FERPA", "Are processing agreements in place with vendors that receive clips?", "gap",
            f"agreements are signed with {d}, yet raw clips go to the recognition and voice vendors",
            "Sign agreements before any child footage is sent.")
    else:
        add("dpa", "COPPA / FERPA", "Are processing agreements in place with vendors that receive clips?", "pass",
            f"agreements are signed with {d}")
    iso = f.text("isolation")
    add("isolation", "FERPA", "Is each customer's data isolated?", "pass" if iso and "separate" in iso.lower() else "unknown",
        f"data is stored in {iso}" if iso else "isolation is not stated")
    if f.ok("rosters"):
        add("school_official", "FERPA", "Is there a written school-official agreement for imported rosters?",
            "pass" if f.ok("school_official") else "unknown",
            f"rosters come from {f.text('rosters')}, but the notes mention no school-official agreement"
            if not f.ok("school_official") else "an agreement is named",
            "" if f.ok("school_official") else "Ask whether each district has designated the platform a school official.")
    add("biometric_notice", "COPPA", "Is the athlete-recognition use disclosed to parents?",
        "pass" if f.ok("biometric_notice") else "unknown",
        "disclosure is named" if f.ok("biometric_notice") else "the notes do not describe recognition of children's faces or numbers",
        "" if f.ok("biometric_notice") else "Ask what is disclosed, and what is stored from recognition.")
    add("deletion_process", "COPPA", "Can a parent have a child's data deleted?",
        "pass" if f.ok("deletion_process") else "unknown",
        "a process is named" if f.ok("deletion_process") else "no deletion process is described",
        "" if f.ok("deletion_process") else "Ask for a deletion process and its time limit.")
    counts = {s: sum(i["status"] == s for i in items) for s in ("pass", "gap", "unknown")}
    return {"applies_coppa": bool(young is not None and young < 13), "items": items, "counts": counts,
            "label": "Screening against public COPPA and FERPA requirements. Not legal advice."}


def agency_scorecard(f: Facts) -> dict:
    items = []

    def add(key: str, weight: int, earned: float | None, why: str, ask: str = ""):
        items.append({"key": key, "weight": weight, "earned": earned, "why": why, "ask": ask, "cites": f.cites(key)})

    price_claim = f.by.get("agency_price", {})
    price = f.n("agency_price")
    unconfirmed = ""
    if price is None and price_claim.get("last_readable"):
        price = num(price_claim["last_readable"]["display"])
        unconfirmed = " (last readable price; the latest change order is illegible)"
    budget = f.n("build_budget")
    if price is None or budget is None:
        add("agency_price", 15, None, "price or budget not established")
    elif price <= budget:
        add("agency_price", 15, 15, f"${price:,.0f} is within the ${budget:,.0f} budget{unconfirmed}")
    else:
        add("agency_price", 15, 0, f"${price:,.0f} is ${price - budget:,.0f} over the ${budget:,.0f} budget{unconfirmed}",
            "Confirm the current price in writing and bring it inside the budget or cut scope.")
    m = f.n("milestones")
    add("milestones", 10, None if m is None else 10 if m >= 4 else 4, "milestone count not established" if m is None
        else f"{m:.0f} milestones", "Tie payments to milestones with acceptance tests.")
    up = f.n("upfront_pct")
    add("upfront_pct", 10, None if up is None else 10 if up <= 30 else 0,
        "not established" if up is None else f"{up:.0f}% is due before work starts",
        "" if up is None or up <= 30 else "Reduce the upfront payment to 30% or less.")
    ip = f.text("ip_transfer")
    add("ip_transfer", 20, None if ip is None else 20 if "each" in ip.lower() or "milestone" in ip.lower() else 8,
        "not established" if ip is None else f"IP transfers upon {ip}",
        "" if ip is None or "milestone" in ip.lower() else "Transfer IP as each milestone is paid, with source code in the client's repository.")
    add("definition_of_done", 20, 20 if f.ok("definition_of_done") else 0,
        "defined" if f.ok("definition_of_done") else "the proposal has no Definition of Done",
        "" if f.ok("definition_of_done") else "Add a written Definition of Done per milestone, with acceptance tests.")
    acc = f.text("acceptance")
    add("acceptance", 10, 10 if acc is None else 0,
        "no deemed-acceptance clause" if acc is None else f"{acc}",
        "" if acc is None else "Remove deemed acceptance, or extend the review window and require written sign-off.")
    w = f.n("warranty_days")
    add("warranty_days", 10, None if w is None else 10 if w >= 90 else 5 if w >= 60 else 0,
        "not established" if w is None else f"{w:.0f}-day warranty",
        "" if w is None or w >= 90 else "Ask for a warranty of at least 90 days.")
    sub = f.text("subcontractors")
    add("subcontractors", 5, None if sub is None else 5 if "written" in sub.lower() else 0,
        "not established" if sub is None else f"agency may use subcontractors {sub}",
        "" if sub is None or "written" in sub.lower() else "Require written notice and the same data-handling terms for subcontractors.")
    known = [i for i in items if i["earned"] is not None]
    score = sum(i["earned"] for i in known)
    scope = sum(i["weight"] for i in known)
    pct = round(score / scope * 100) if scope else None
    verdict = "no data" if pct is None else "proceed" if pct >= 75 else "negotiate" if pct >= 50 else "do not sign as written"
    return {"items": items, "score": score, "of": scope, "pct": pct, "verdict": verdict,
            "unknown": [i["key"] for i in items if i["earned"] is None],
            "asks": [i["ask"] for i in items if i["ask"]]}


def network_check(f: Facts) -> dict:
    cams, rate, uplink = f.n("cameras"), f.n("camera_mbps"), f.n("uplink_mbps")
    out = {"cites": f.cites("cameras", "camera_mbps", "uplink_mbps"),
           "remote_update": "described" if f.ok("remote_update") else "not described in the spec"}
    if None in (cams, rate, uplink):
        return {**out, "status": "unknown", "why": "camera count, stream rate or uplink is not established"}
    need = cams * rate
    if need > uplink:
        return {**out, "status": "gap", "need_mbps": need, "uplink_mbps": uplink,
                "why": f"{cams:.0f} cameras at {rate:.0f} Mbps need {need:.0f} Mbps; the uplink is {uplink:.0f} Mbps, "
                       f"short by {need - uplink:.0f}. Live upload of every stream cannot work: record locally and upload after the game."}
    return {**out, "status": "pass", "need_mbps": need, "uplink_mbps": uplink,
            "why": f"{need:.0f} Mbps needed against a {uplink:.0f} Mbps uplink"}


def findings(f: Facts, cost: dict, privacy: dict, agency: dict, net: dict) -> list[dict]:
    out = []
    for r in cost.get("rows", []):
        if r.get("recommendation", "").startswith("buy") and r.get("breakeven_stories"):
            out.append({"severity": "info", "area": "Build vs buy", "text": f"{r['component']}: buy. {r['note']}."})
        if r.get("condition"):
            out.append({"severity": "high", "area": "Build vs buy", "text": f"{r['component']}: {r['condition']}."})
    for i in privacy["items"]:
        if i["status"] == "gap":
            out.append({"severity": "high", "area": "Privacy", "text": f"{i['law']}: {i['why']}."})
    if agency["pct"] is not None:
        out.append({"severity": "high" if agency["pct"] < 50 else "med", "area": "Agency",
                    "text": f"Proposal scores {agency['score']} of {agency['of']} known points: {agency['verdict']}."})
    if net["status"] == "gap":
        out.append({"severity": "high", "area": "Edge network", "text": net["why"]})
    sp = f.n("story_phase")
    if sp is not None and sp >= 3:
        out.append({"severity": "med", "area": "Roadmap",
                    "text": f"Story creation, the product's differentiator, is Phase {sp:.0f}; the first paid pilots would "
                            "see none of it. Consider a thin story slice in Phase 1."})
    order = {"high": 0, "med": 1, "info": 2}
    return sorted(out, key=lambda x: order[x["severity"]])


def advise(claims: list[dict], pilots: float | None = None, stories: float | None = None) -> dict:
    f = Facts(claims)
    cost = cost_model(f, pilots, stories)
    privacy, agency, net = privacy_checklist(f), agency_scorecard(f), network_check(f)
    return {"cost": cost, "privacy": privacy, "agency": agency, "network": net,
            "findings": findings(f, cost, privacy, agency, net)}
