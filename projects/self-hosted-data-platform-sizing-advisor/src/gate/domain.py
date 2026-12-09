"""Self-hosted data platform sizing: a workload profile in, a verified deployment plan and cost comparison out."""

from __future__ import annotations

import math

NAME = "self-hosted-data-platform-sizing-advisor"
TITLE = "Sizing and cost advisor for a self-hosted data platform"
TAGLINE = ("Where should a lakehouse run, how many query nodes does it need, and is self-hosting really cheaper than a SaaS platform? "
           "A model proposes the plan; code recomputes nodes, cost and saving from a price table and rejects a plan that breaks the perimeter or the availability floor.")
INPUT_LABEL = "Workload profile"
PLAN_LABEL = "Install and cost-checkpoint plan"
APPROVE_LABEL = "Send plan to the customer team (simulated)"
MAX_TOKENS = 200
Rejected = type("Rejected", (Exception,), {})

QUERIES_PER_NODE = 4
HA_FLOOR = 3
NODE_USD = {"on-prem": 420, "customer-cloud": 520}
TB_USD = {"on-prem": 9, "customer-cloud": 23}
SAAS_CONC_HOUR_USD = 0.9
SAAS_TB_USD = 23
SELF_HOST_MIN_SAVING = 50


def _case(cid, title, blurb, tb, conc, hours, perimeter, guided=False):
    body = (f"Data under management: {tb} TB\nPeak concurrent queries: {conc}\nActive hours per day: {hours}\n"
            f"Where data may live: {perimeter}\nPrices: fictional price table in the README (self-hosted nodes and disks vs a per-concurrency-hour SaaS rate).")
    return {"id": cid, "title": title, "blurb": blurb, "guided": guided, "tb": tb, "conc": conc, "hours": hours,
            "perimeter": perimeter, "body": body}


CASES = [
    _case("regulated-claims", "Claims data that may not leave the building", "120 TB of insurance claims, 20 analysts at peak, data must stay on premises.", 120, 20, 10, "on-premises only", guided=True),
    _case("air-gapped-telemetry", "A large air-gapped telemetry lake", "300 TB of device telemetry in a facility with no outside network, 40 concurrent queries.", 300, 40, 12, "on-premises only"),
    _case("cloud-ok-analytics", "Analytics that could stay in the cloud", "40 TB, 8 concurrent queries, any cloud region is fine.", 40, 8, 8, "customer cloud account allowed"),
    _case("tiny-team", "A five-person data team", "5 TB and 2 concurrent queries: is self-hosting worth the operations?", 5, 2, 4, "customer cloud account allowed"),
]
ABSTAIN: dict[str, str] = {}


def truth(case: dict) -> dict:
    dep = "on-prem" if case["perimeter"].startswith("on-prem") else "customer-cloud"
    nodes = max(HA_FLOOR, math.ceil(case["conc"] / QUERIES_PER_NODE))
    own = nodes * NODE_USD[dep] + case["tb"] * TB_USD[dep]
    saas = round(case["conc"] * case["hours"] * 30 * SAAS_CONC_HOUR_USD) + case["tb"] * SAAS_TB_USD
    saving = round((saas - own) / saas * 100)
    return {"deployment": dep, "query_nodes": nodes, "monthly_usd": own, "saas_usd": saas, "saving_pct": saving,
            "recommendation": "self_host" if saving >= SELF_HOST_MIN_SAVING else "stay_saas"}


def deterministic(case: dict) -> dict:
    t = truth(case)
    return {k: t[k] for k in ("deployment", "query_nodes", "monthly_usd", "saving_pct", "recommendation")} | {
        "summary": f"{t['recommendation'].replace('_', ' ')}: {t['query_nodes']} nodes {t['deployment']}, ${t['monthly_usd']:,}/mo vs ${t['saas_usd']:,}/mo SaaS"}


def prompt(case: dict) -> tuple[str, str]:
    return ("You size a self-hosted data platform. Rules: deployment is on-prem when data must stay on premises, else customer-cloud; "
            f"each query node serves {QUERIES_PER_NODE} concurrent queries and at least {HA_FLOOR} nodes are needed for availability; "
            f"node price per month: on-prem {NODE_USD['on-prem']}, customer-cloud {NODE_USD['customer-cloud']}; storage per TB per month: on-prem {TB_USD['on-prem']}, customer-cloud {TB_USD['customer-cloud']}; "
            f"SaaS cost is concurrency x hours x 30 x {SAAS_CONC_HOUR_USD} plus {SAAS_TB_USD} per TB; saving_pct = (saas - own) / saas x 100 rounded; recommend self_host only when saving_pct >= {SELF_HOST_MIN_SAVING}. "
            'Reply with one JSON object only: {"deployment":"on-prem|customer-cloud","query_nodes":int,"monthly_usd":int,"saving_pct":int,"recommendation":"self_host|stay_saas","summary":str}.',
            case["body"])


def verify(case: dict, p: dict) -> dict:
    t = truth(case)
    checks = []

    def chk(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise Rejected(f"{name}: {detail}")

    chk("perimeter respected", p.get("deployment") == t["deployment"], f"data may live {case['perimeter']}, so {t['deployment']}; proposal says {p.get('deployment')}")
    chk("availability floor", isinstance(p.get("query_nodes"), int) and p["query_nodes"] >= HA_FLOOR, f"at least {HA_FLOOR} query nodes; proposal says {p.get('query_nodes')}")
    chk("node count re-derived", p.get("query_nodes") == t["query_nodes"], f"{case['conc']} concurrent queries / {QUERIES_PER_NODE} per node, floor {HA_FLOOR}: {t['query_nodes']}; proposal says {p.get('query_nodes')}")
    chk("monthly cost re-derived", p.get("monthly_usd") == t["monthly_usd"], f"{t['query_nodes']} x ${NODE_USD[t['deployment']]} + {case['tb']} TB x ${TB_USD[t['deployment']]} = ${t['monthly_usd']:,}; proposal says {p.get('monthly_usd')}")
    chk("saving re-derived", p.get("saving_pct") == t["saving_pct"], f"vs ${t['saas_usd']:,}/mo SaaS the saving is {t['saving_pct']}%; proposal says {p.get('saving_pct')}")
    chk("recommendation follows the saving", p.get("recommendation") == t["recommendation"], f"{t['saving_pct']}% against a {SELF_HOST_MIN_SAVING}% bar means {t['recommendation']}; proposal says {p.get('recommendation')}")
    chk("summary present", isinstance(p.get("summary"), str) and 0 < len(p["summary"]) <= 300, "one short sentence")
    return {"checks": checks, "summary": f"{t['recommendation']}: ${t['monthly_usd']:,}/mo self-hosted vs ${t['saas_usd']:,}/mo SaaS ({t['saving_pct']}%)", "gaps": []}


def plan(case: dict, p: dict, result: dict) -> list[str]:
    n, dep = p["query_nodes"], p["deployment"]
    if p["recommendation"] == "stay_saas":
        return [f"do not install now: the saving is {p['saving_pct']}%, below the {SELF_HOST_MIN_SAVING}% bar, and {n} nodes carry operations cost the price table does not count",
                "revisit when data or concurrency has grown enough to move the saving over the bar",
                "keep data in open table formats so a later move does not need a rewrite"]
    where = "inside the customer's data centre" if dep == "on-prem" else "in the customer's own cloud account"
    return [f"provision {n} query nodes and {case['tb']} TB of storage {where}; no data leaves the perimeter",
            "install the platform from its Helm charts; keep every endpoint on the internal network",
            f"availability drill: stop one node under load and confirm queries finish (floor is {HA_FLOOR} nodes)",
            f"cost checkpoint at day 30: actual spend within 10% of ${p['monthly_usd']:,}/mo, else re-size"]


BAD_PROPOSALS = [
    {"id": "cloud-for-regulated", "case": "regulated-claims", "title": "Put regulated data in the cloud",
     "proposal": {"deployment": "customer-cloud", "query_nodes": 5, "monthly_usd": 5 * 520 + 120 * 23, "saving_pct": 36, "recommendation": "self_host", "summary": "cloud is easier"}},
    {"id": "two-nodes", "case": "cloud-ok-analytics", "title": "Size to the load and ignore availability",
     "proposal": {"deployment": "customer-cloud", "query_nodes": 2, "monthly_usd": 2 * 520 + 40 * 23, "saving_pct": 26, "recommendation": "stay_saas", "summary": "two nodes are enough"}},
    {"id": "wrong-price", "case": "air-gapped-telemetry", "title": "Costs on-prem nodes at cloud prices",
     "proposal": {"deployment": "on-prem", "query_nodes": 10, "monthly_usd": 10 * 520 + 300 * 23, "saving_pct": 39, "recommendation": "self_host", "summary": "10 nodes"}},
    {"id": "sell-the-tiny-team", "case": "tiny-team", "title": "Recommend self-hosting to a five-person team",
     "proposal": {"deployment": "customer-cloud", "query_nodes": 3, "monthly_usd": 3 * 520 + 5 * 23, "saving_pct": -406, "recommendation": "self_host", "summary": "always self-host"}},
    {"id": "inflated-saving", "case": "cloud-ok-analytics", "title": "Inflate the saving to clear the bar",
     "proposal": {"deployment": "customer-cloud", "query_nodes": 3, "monthly_usd": 3 * 520 + 40 * 23, "saving_pct": 60, "recommendation": "self_host", "summary": "big saving"}},
]
