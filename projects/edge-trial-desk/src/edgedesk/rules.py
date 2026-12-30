"""Replays the hour against a trial policy. It sees only what a filter would see in a request and its history."""
from collections import Counter, defaultdict
from dataclasses import asdict

from .traffic import BOTS, FRIENDS, LABELS, PEOPLE, Request

RULES = {
    "rate": "Too many requests from one address",
    "script": "Web page fetched by a client that never ran the page script",
    "datacenter": "Comes from a datacenter network",
    "tool": "Browser name says it is a tool",
    "login": "Address fails most of its sign-ins",
    "hoard": "Holds many carts and never pays",
}
ALLOW = {
    "crawler": "Let verified search crawlers through",
    "partner": "Let requests with a partner API key through",
    "agent": "Let signed shopping agents through",
}
TARGET_BOTS, TARGET_PEOPLE = 90.0, 0.5


def decide(traffic: list[Request], on: set[str], allow: set[str], rate_limit: int, challenge: bool,
           app_sdk: bool) -> list[str]:
    """One verdict per request: "" (passes), "allow:<why>", "challenge:script" or "block:<rule>"."""
    per_ip = Counter(r.ip for r in traffic)
    tries, fails, holds, paid = Counter(), Counter(), Counter(), set()
    for r in traffic:
        if r.path == "/login":
            tries[r.ip] += 1
            fails[r.ip] += r.status == 401
        if r.path == "/cart/hold":
            holds[r.session] += 1
        if r.path == "/checkout":
            paid.add(r.session)

    def judge(r: Request) -> str:
        for name, seen in (("crawler", r.verified_crawler), ("partner", r.api_key), ("agent", r.signed_agent)):
            if seen and name in allow:
                return f"allow:{name}"
        hits = {
            "rate": per_ip[r.ip] > rate_limit,
            "tool": any(t in r.agent for t in ("Headless", "python-requests", "curl")),
            "login": r.path == "/login" and tries[r.ip] >= 3 and fails[r.ip] >= 0.6 * tries[r.ip],
            "hoard": holds[r.session] >= 60 and r.session not in paid,
            "datacenter": r.network == "datacenter",
            "script": not r.ran_script and not r.path.startswith("/api/")
            and not (app_sdk and r.path.startswith("/app/")),
        }
        for name in ("rate", "tool", "login", "hoard", "datacenter"):
            if name in on and hits[name]:
                return f"block:{name}"
        if "script" in on and hits["script"]:
            return "challenge:script" if challenge else "block:script"
        return ""

    return [judge(r) for r in traffic]


def stopped(r: Request, verdict: str) -> bool:
    # A person passes a challenge in a browser; the app and every automated client here cannot.
    if verdict == "challenge:script":
        return r.kind not in ("shoppers", "office")
    return verdict.startswith("block:")


def replay(traffic: list[Request], **policy) -> dict:
    verdicts = decide(traffic, **policy)
    total, hit, why, sample = Counter(), Counter(), defaultdict(Counter), {}
    challenged = 0
    for r, v in zip(traffic, verdicts, strict=True):
        total[r.kind] += 1
        s = stopped(r, v)
        hit[r.kind] += s
        challenged += v == "challenge:script" and not s
        if s:
            why[r.kind][v.split(":")[1]] += 1
        # One line per group, a stopped one if there is any.
        if r.kind not in sample or (s and not sample[r.kind]["stopped"]):
            row = asdict(r)
            row.pop("kind")
            sample[r.kind] = {**row, "verdict": v or "passes", "stopped": s}
    groups = [{"kind": k, "label": LABELS[k], "class": c, "total": total[k], "stopped": hit[k],
               "why": [{"rule": RULES[n], "count": m} for n, m in why[k].most_common()], "sample": sample[k]}
              for c, kinds in (("bot", BOTS), ("person", PEOPLE), ("friend", FRIENDS)) for k in kinds]
    bots, people = sum(total[k] for k in BOTS), sum(total[k] for k in PEOPLE)
    bot_pct = round(100 * sum(hit[k] for k in BOTS) / bots, 1)
    people_pct = round(100 * sum(hit[k] for k in PEOPLE) / people, 2)
    partners = hit["crawler"] + hit["partner"]
    criteria = [
        {"text": f"At least {TARGET_BOTS:.0f}% of bot requests stopped", "got": f"{bot_pct}%",
         "met": bot_pct >= TARGET_BOTS},
        {"text": f"At most {TARGET_PEOPLE}% of people's requests stopped", "got": f"{people_pct}%",
         "met": people_pct <= TARGET_PEOPLE},
        {"text": "Search crawler and partner feed never stopped", "got": f"{partners} requests stopped",
         "met": partners == 0},
    ]
    return {"requests": len(traffic), "bot_pct": bot_pct, "people_pct": people_pct, "challenged": challenged,
            "groups": groups, "criteria": criteria}
