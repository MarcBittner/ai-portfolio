import hashlib
from dataclasses import dataclass

STATES_LIVE = {"PA", "NJ", "MI", "OH", "IL", "AZ", "CO", "VA"}
EXCLUDED = {"ex-1001", "ex-2002"}
WATCHLIST = {"vladimir testov", "jane sanctioned"}


@dataclass(frozen=True)
class Service:
    id: str
    name: str
    owner: str
    contract: str
    budget_ms: int
    base_ms: int
    external: bool


SERVICES = [
    Service("kyc", "Identity verification (KYC)", "Compliance", "kyc.v3", 120, 62, True),
    Service("aml", "Fraud and AML screening", "Risk", "aml.v2", 90, 41, True),
    Service("geo", "Geolocation compliance", "Legal", "geo.v4", 60, 24, True),
    Service("rg", "Responsible gaming registry", "Responsible Gaming", "rg.v1", 40, 11, False),
    Service("notify", "Player communications", "Marketing", "notify.v2", 50, 19, False),
]
BY_ID = {s.id: s for s in SERVICES}
REQUIRED = {
    "kyc": {"full_name", "dob", "ssn_last4"},
    "aml": {"full_name", "email"},
    "geo": {"state"},
    "rg": {"player_ref"},
    "notify": {"email", "phone"},
}
SAMPLES = [
    {"label": "Clean signup (PA)", "full_name": "Dana Reyes", "dob": "1992-04-11", "ssn_last4": "4821",
     "email": "dana@example.com", "phone": "+12155550101", "state": "PA", "player_ref": "pl-7001"},
    {"label": "Under 21", "full_name": "Sam Ortiz", "dob": "2008-09-02", "ssn_last4": "1180",
     "email": "sam@example.com", "phone": "+12155550102", "state": "NJ", "player_ref": "pl-7002"},
    {"label": "Self-excluded player", "full_name": "Lee Park", "dob": "1988-01-30", "ssn_last4": "9034",
     "email": "lee@example.com", "phone": "+13135550103", "state": "MI", "player_ref": "ex-1001"},
    {"label": "Outside licensed state", "full_name": "Kim Adler", "dob": "1990-06-18", "ssn_last4": "7712",
     "email": "kim@example.com", "phone": "+12125550104", "state": "NY", "player_ref": "pl-7004"},
    {"label": "Watchlist hit", "full_name": "Jane Sanctioned", "dob": "1979-12-05", "ssn_last4": "3302",
     "email": "jane@example.com", "phone": "+16025550105", "state": "AZ", "player_ref": "pl-7005"},
    {"label": "Missing field (contract break)", "full_name": "Ari Cho", "dob": "1995-02-14",
     "email": "ari@example.com", "phone": "+13125550106", "state": "IL", "player_ref": "pl-7006"},
]


def age_on(dob: str, today: str = "2026-12-20") -> int:
    y, m, d = (int(x) for x in dob.split("-"))
    ty, tm, td = (int(x) for x in today.split("-"))
    return ty - y - ((tm, td) < (m, d))


def latency(service: Service, player: dict) -> int:
    h = hashlib.sha256(f"{service.id}:{player.get('player_ref', '')}".encode()).digest()[0]
    return service.base_ms + h % (service.budget_ms // 2 + 1)


def check_contract(service: Service, player: dict) -> list[str]:
    return sorted(f for f in REQUIRED[service.id] if not player.get(f))


def call(service: Service, player: dict) -> dict:
    missing = check_contract(service, player)
    step = {"service": service.id, "name": service.name, "contract": service.contract,
            "owner": service.owner, "budget_ms": service.budget_ms}
    if missing:
        return {**step, "ms": 1, "ok": False, "outcome": "contract_error",
                "detail": f"{service.contract} requires {', '.join(missing)}"}
    ms = latency(service, player)
    verdict = _decide(service.id, player)
    return {**step, "ms": ms, "ok": verdict[0], "outcome": verdict[1], "detail": verdict[2],
            "over_budget": ms > service.budget_ms}


def _decide(sid: str, p: dict) -> tuple[bool, str, str]:
    if sid == "kyc":
        a = age_on(p["dob"])
        return (a >= 21, "pass" if a >= 21 else "deny_underage", f"age {a}, document score 0.97")
    if sid == "aml":
        hit = p["full_name"].lower() in WATCHLIST
        return (not hit, "review" if hit else "clear", "name matches watchlist entry" if hit else "no matches")
    if sid == "geo":
        ok = p["state"] in STATES_LIVE
        return (ok, "pass" if ok else "deny_state", f"{p['state']} {'licensed' if ok else 'not licensed'}")
    if sid == "rg":
        ex = p["player_ref"] in EXCLUDED
        return (not ex, "self_excluded" if ex else "clear", "active self-exclusion" if ex else "no exclusion")
    return (True, "queued", "welcome email and SMS queued")


def signup(player: dict) -> dict:
    steps, decision = [], "approved"
    for s in SERVICES:
        if s.id == "notify" and decision != "approved":
            steps.append({"service": s.id, "name": s.name, "contract": s.contract, "owner": s.owner,
                          "budget_ms": s.budget_ms, "ms": 0, "ok": True, "outcome": "skipped",
                          "detail": "no player communications for a denied signup"})
            continue
        r = call(s, player)
        steps.append(r)
        if not r["ok"] and decision == "approved":
            decision = "manual_review" if r["outcome"] in ("review", "contract_error") else "denied"
    total = sum(x["ms"] for x in steps)
    budget = sum(s.budget_ms for s in SERVICES)
    return {"decision": decision, "steps": steps, "total_ms": total, "budget_ms": budget,
            "within_budget": total <= budget and not any(x.get("over_budget") for x in steps),
            "stopped_on": next((x["service"] for x in steps if not x["ok"]), None)}


CHANGES = {
    "sms-on-signup": ("Marketing", "Send a welcome SMS at signup", ["notify"], 8, "notify.v2 adds optional field; backward compatible"),
    "ssn-optional": ("Product", "Make SSN last four optional", ["kyc"], 0, "kyc.v3 requires ssn_last4: breaking, needs kyc.v4 and vendor sign-off"),
    "state-expansion": ("Legal", "Open signup in New York", ["geo", "rg"], 3, "geo.v4 licensed list is data, not schema; rg registry needs NY feed"),
    "extra-aml-rule": ("Risk", "Add a second AML vendor check", ["aml"], 55, "aml.v2 unchanged, but a serial second call adds latency"),
    "passkey-login": ("Security", "Offer passkeys at registration", ["kyc", "notify"], 14, "new optional field on kyc.v3, notify.v2 gets a new template"),
}


def change_check(key: str) -> dict:
    if key not in CHANGES:
        raise KeyError(key)
    stakeholder, ask, ids, add_ms, note = CHANGES[key]
    cur = sum(s.budget_ms for s in SERVICES)
    new = cur + add_ms
    over = [i for i in ids if BY_ID[i].base_ms + add_ms // len(ids) > BY_ID[i].budget_ms]
    breaking = "breaking" in note
    ext = [i for i in ids if BY_ID[i].external]
    verdict = "blocked" if breaking else "needs_review" if (over or add_ms > 40) else "ship"
    return {"key": key, "stakeholder": stakeholder, "ask": ask, "services": ids,
            "external_partners": ext, "added_ms": add_ms, "budget_before_ms": cur, "projected_ms": new,
            "contract_note": note, "verdict": verdict,
            "owners_to_consult": sorted({BY_ID[i].owner for i in ids})}
