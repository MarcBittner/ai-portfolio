"""Synthetic corpus, prospects and labelled questions. Every company, person and URL is fictional."""
from __future__ import annotations

from typing import Any

AS_OF = "2026-12-01"


def _d(i: str, host: str, title: str, text: str, published: str, pop: float = 0.3) -> dict[str, Any]:
    return {"id": i, "url": f"https://{host}/{i}", "host": host, "title": title, "text": text,
            "published": published, "pop": pop}


NW, TR, LB = "newswire.example", "trade-review.example", "labourboard.example"
DOCS_H = "docs.parcelwire.example"
CM, ST = "community.parcelwire.example", "status.parcelwire.example"
LA, FR, LX = "ledger-authority.example", "filings-registry.example", "lexmonitor.example"

CORPUS: list[dict[str, Any]] = [
    _d("s01", NW, "Halden Freight closes $18M Series B",
       "Halden Freight raised $18M in a Series B led by Marlow Capital. The money will fund two new regional hubs. "
       "CEO Ines Vaerma said hiring doubles by spring.", "2026-11-12", 0.5),
    _d("s02", NW, "Tidewell Logistics adds $7M to its seed",
       "Tidewell Logistics secured a $7M extension to its seed from Brightpath Ventures. "
       "It will grow its route-planning team to 25 engineers.", "2026-10-20", 0.3),
    _d("s03", TR, "Corvane Cold Chain appoints new CTO",
       "Corvane Cold Chain named Priya Nandakumar as chief technology officer, replacing Oleg Strand, "
       "who leaves in December. The company runs 140 refrigerated trucks.", "2026-11-03", 0.4),
    _d("s04", TR, "Halden Freight launches live pallet tracking",
       "Halden Freight released PalletView, a live tracking product for pallets across 30 depots. "
       "Pricing starts at $400 a month per depot.", "2026-10-28", 0.4),
    _d("s05", LB, "Marrow Freight opens 40 engineering roles",
       "Marrow Freight opened 40 engineering roles in Denver and Lisbon after buying Gantry Routes. "
       "Open roles include 12 machine learning engineers.", "2026-11-18", 0.3),
    _d("s06", NW, "Halden Freight raises $6M Series A",
       "Halden Freight raised $6M in a Series A funding round led by Oakline Partners. It operates in five cities.",
       "2025-03-10", 0.6),
    _d("s07", NW, "Tidewell Logistics emerges from stealth",
       "Tidewell Logistics emerges with a $3M seed funding round. The logistics startup plans a pilot in Ohio.",
       "2024-06-02", 0.3),
    _d("s08", TR, "Corvane Cold Chain names Oleg Strand CTO",
       "Corvane Cold Chain appointed Oleg Strand as its chief technology officer. He joins from a rail operator.",
       "2023-05-14", 0.3),
    _d("s09", LB, "Marrow Freight opens 15 roles",
       "Marrow Freight is hiring 15 engineers in Denver. The freight company says machine learning is a priority.",
       "2025-08-01", 0.2),
    _d("s10", TR, "Freight rates soften in the third quarter",
       "Spot freight rates fell 4% in the third quarter as shippers cut volumes. Analysts expect a flat winter.",
       "2026-10-05", 0.5),
    _d("s11", TR, "How to choose a transport management system",
       "A guide to picking a transport management system for logistics startups. Compare pricing, funding "
       "stability of the vendor and integrations.", "2026-09-20", 0.7),
    _d("s12", NW, "Top 50 logistics startups to watch",
       "Our annual list of logistics startups to watch, with funding and hiring notes for each. "
       "Halden Freight, Tidewell Logistics and Marrow Freight all appear.", "2026-01-15", 0.95),

    _d("d01", DOCS_H, "Replaying a failed webhook delivery",
       "To resend an event that your endpoint rejected, call POST /v3/deliveries/{id}/replay. "
       "Replays keep the original event id and are signed with the current secret.", "2026-08-14", 0.5),
    _d("d02", DOCS_H, "Webhook signing and secret rotation",
       "Each webhook carries an HMAC-SHA256 signature in the X-Pw-Signature header. "
       "After you rotate a secret, the old one stays valid for 24 hours.", "2026-07-02", 0.4),
    _d("d03", DOCS_H, "Rate limits",
       "The API allows 600 requests per minute per key. Bursts above the limit return 429 with a Retry-After header.",
       "2026-09-09", 0.5),
    _d("d04", DOCS_H, "Pagination with cursors",
       "List endpoints return a next_cursor field. Pass it as the cursor query parameter; offset paging was "
       "removed in v3.", "2026-06-20", 0.4),
    _d("d05", DOCS_H, "Idempotency keys",
       "Send an Idempotency-Key header on POST requests. Keys are remembered for 48 hours and a repeat returns "
       "the stored response.", "2026-05-30", 0.4),
    _d("d06", DOCS_H, "Retrying webhooks (v2)",
       "Failed webhook deliveries are retried by calling POST /v2/webhooks/{id}/retry. This endpoint is deprecated.",
       "2024-02-11", 0.6),
    _d("d07", DOCS_H, "Rate limits (v2)",
       "The API allows 100 requests per minute. Exceeding the request limit returns 503.", "2024-02-11", 0.5),
    _d("d08", DOCS_H, "Offset pagination (v2)",
       "Use the offset and limit parameters to page through results of a list request.", "2024-02-11", 0.5),
    _d("d09", CM, "Why we moved to cursor pagination",
       "A community write-up on moving a large export job from offset paging to cursors, with timings.",
       "2026-03-02", 0.3),
    _d("d10", ST, "Incident: webhook delivery delays",
       "Webhook deliveries were delayed by up to 12 minutes on 2 October. Retried deliveries recovered "
       "automatically.", "2026-10-02", 0.4),
    _d("d11", CM, "Retry loops in Node: a cautionary tale",
       "My handler retried a failed webhook five times and charged a customer twice. Thread with 40 replies.",
       "2025-11-20", 0.8),
    _d("d12", DOCS_H, "Changelog v3.0",
       "v3 replaces offset paging with cursors and raises the rate limit to 600 requests per minute.",
       "2026-01-12", 0.3),

    _d("r01", LA, "Incident reporting deadline shortened",
       "The Ledger Authority shortened the incident reporting deadline for payment firms from 72 hours to "
       "24 hours, effective 1 March 2027. Firms must file through the registry portal.", "2026-10-15", 0.5),
    _d("r02", LA, "Capital requirements for e-money institutions",
       "Minimum capital for e-money institutions rises to 350,000 EUR on 1 July 2027. "
       "Existing firms have until 2028 to comply.", "2026-09-30", 0.4),
    _d("r03", FR, "Enforcement notices: late annual reports",
       "The registry fined Nordvale Payments EUR 90,000 and Kestrel Pay EUR 40,000 for filing annual reports "
       "late.", "2026-11-05", 0.4),
    _d("r04", FR, "Guidance on outsourcing to cloud providers",
       "Updated guidance requires firms to keep an exit plan for each critical cloud provider and to test it "
       "every 12 months.", "2026-08-20", 0.4),
    _d("r05", LA, "Penalties for unlicensed custody",
       "Unlicensed custody of customer crypto-assets carries fines up to 5% of annual turnover.",
       "2026-07-12", 0.4),
    _d("r06", LA, "Incident reporting rules (2023)",
       "Payment firms must report a major incident within 72 hours of detection.", "2023-04-03", 0.6),
    _d("r07", LA, "Capital requirements (2022)",
       "E-money institutions must hold minimum capital of 125,000 EUR.", "2022-02-18", 0.5),
    _d("r08", FR, "Enforcement notices 2024",
       "The registry fined Alderport Pay EUR 25,000 for filing late and Brightmoor EUR 10,000 for missing reports.",
       "2024-09-09", 0.4),
    _d("r09", FR, "Outsourcing guidance (2021)",
       "Firms should assess the risks of outsourcing to cloud providers and notify the registry of material "
       "arrangements.", "2021-06-30", 0.3),
    _d("r10", LX, "Ten things to know about the new reporting rules",
       "Our summary of the new reporting deadline, capital requirements and fines for firms that file late. "
       "Subscribe for weekly updates on payment regulation.", "2026-11-20", 0.9),
    _d("r11", LX, "Payment regulation roundup",
       "This week: outsourcing, custody and reporting deadlines. Opinion pieces on what regulators want next.",
       "2026-11-27", 0.8),
    _d("r12", NW, "Regulators court the payments industry",
       "Officials spoke at a conference about incident reporting, capital and supervision priorities for next year.",
       "2026-10-30", 0.5),
]


def _q(qid: str, text: str, gold: dict[str, int], facts: list[str], fresh_days: int | None) -> dict[str, Any]:
    return {"id": qid, "text": text, "gold": gold, "facts": facts, "fresh_days": fresh_days}


PROSPECTS: dict[str, dict[str, Any]] = {
    "scout": {
        "id": "scout", "name": "Scout: sales research agent",
        "tagline": "An agent that briefs account executives on target accounts; freshness and a tight cost budget.",
        "weights": {"quality": 0.4, "fresh": 0.35, "latency": 0.1, "cost": 0.15},
        "expected_winners": ["hybrid_fresh"],
        "notes": [
            {"id": "N1", "date": "2026-11-19", "who": "VP Engineering",
             "text": "We build a research agent for account executives. It answers questions about target accounts: "
                     "funding, leadership changes, product launches and hiring."},
            {"id": "N2", "date": "2026-11-19", "who": "VP Engineering",
             "text": "Freshness is the whole point: anything older than the last 90 days is noise for us. "
                     "Reps have been burned by year-old funding news."},
            {"id": "N3", "date": "2026-11-19", "who": "Head of Product",
             "text": "Today we use a SERP proxy, the incumbent. Answers are often stale. "
                     "We run about 2M queries a month and the budget is $12,500 a month."},
            {"id": "N4", "date": "2026-11-19", "who": "VP Engineering",
             "text": "The agent runs inline in a rep's browser, so p95 latency must stay under 600 ms."},
            {"id": "N5", "date": "2026-11-26", "who": "Security lead",
             "text": "Security will want a SOC 2 report and a zero data retention statement before any pilot."},
            {"id": "N6", "date": "2026-11-26", "who": "Head of Product",
             "text": "Pilot success: the right source in the top 3 for at least 80% of our questions."},
        ],
        "questions": [
            _q("q1", "Which logistics startups announced a funding round this quarter?",
               {"s01": 2, "s02": 2}, ["$18M", "$7M"], 90),
            _q("q2", "Who is the new CTO at Corvane Cold Chain?", {"s03": 2}, ["Priya Nandakumar"], 90),
            _q("q3", "What did Halden Freight ship recently?", {"s04": 2}, ["PalletView"], 90),
            _q("q4", "Which freight companies are hiring machine learning engineers right now?",
               {"s05": 2}, ["12 machine learning"], 90),
            _q("q5", "How much money has Halden Freight raised most recently?", {"s01": 2}, ["$18M"], 90),
        ],
    },
    "devdocs": {
        "id": "devdocs", "name": "Devdocs: coding assistant for an API",
        "tagline": "An assistant that answers questions about a payments-style API; current docs must beat old versions.",
        "weights": {"quality": 0.6, "fresh": 0.2, "latency": 0.1, "cost": 0.1},
        "expected_winners": ["keyword", "semantic"],
        "notes": [
            {"id": "N1", "date": "2026-11-21", "who": "Staff Engineer",
             "text": "Our assistant answers developer questions about our API inside the IDE. "
                     "Questions are phrased in plain language, not in our terminology."},
            {"id": "N2", "date": "2026-11-21", "who": "Staff Engineer",
             "text": "We shipped v3 in January. Answers that cite v2 pages are wrong and cause support tickets, "
                     "so only sources from the last 14 months are acceptable."},
            {"id": "N3", "date": "2026-11-21", "who": "Staff Engineer",
             "text": "Allowlist: docs.parcelwire.example, community.parcelwire.example, status.parcelwire.example;"},
            {"id": "N4", "date": "2026-11-22", "who": "Engineering Manager",
             "text": "About 1M queries a month. Budget is $6,000 a month. In the IDE, p95 latency must be under 450 ms."},
            {"id": "N5", "date": "2026-11-22", "who": "Engineering Manager",
             "text": "We have not used anything but plain keyword search so far, so we have no baseline quality number. "
                     "Pilot success: the right page in the top 3 for at least 80% of questions."},
        ],
        "questions": [
            _q("q1", "How do I retry a failed webhook delivery?", {"d01": 2}, ["/v3/deliveries/{id}/replay"], 420),
            _q("q2", "What is the request rate limit?", {"d03": 2, "d12": 1}, ["600 requests per minute"], 420),
            _q("q3", "How do I page through a large list of results?", {"d04": 2, "d12": 1}, ["next_cursor"], 420),
            _q("q4", "How long is the old signing secret valid after rotation?", {"d02": 2}, ["24 hours"], 420),
            _q("q5", "How do I avoid duplicate charges when a POST is retried?", {"d05": 2}, ["Idempotency-Key"], 420),
        ],
    },
    "regwatch": {
        "id": "regwatch", "name": "Regwatch: regulatory research agent",
        "tagline": "An agent that tracks payment regulation from two trusted sources; the supplied configuration is broken.",
        "weights": {"quality": 0.5, "fresh": 0.3, "latency": 0.05, "cost": 0.15},
        "allowlist_truth": ["ledger-authority.example", "filings-registry.example"],
        "expected_winners": ["keyword", "semantic", "serp_proxy"],
        "notes": [
            {"id": "N1", "date": "2026-11-24", "who": "Head of Compliance",
             "text": "Our analysts ask about payment regulation: deadlines, capital rules, enforcement and guidance. "
                     "Each answer must link the primary source."},
            {"id": "N2", "date": "2026-11-24", "who": "Head of Compliance",
             "text": "Only rules and notices from the last 180 days count; older text is superseded."},
            {"id": "N3", "date": "2026-11-24", "who": "Compliance Engineer",
             "text": "We only trust two primary sources. Allowlist: ledger-authority.example, filings-registry.exmaple;"},
            {"id": "N4", "date": "2026-11-25", "who": "Compliance Engineer",
             "text": "Volume is small, about 200,000 queries a month, budget $2,500 a month. "
                     "Latency is not critical: p95 under 1500 ms."},
            {"id": "N5", "date": "2026-11-25", "who": "Head of Compliance",
             "text": "Legal needs a data processing agreement and a statement on whether queries are stored "
                     "before we can start. Pilot success: the primary source in the top 3 for 80% of questions."},
        ],
        "questions": [
            _q("q1", "What is the new incident reporting deadline for payment firms?", {"r01": 2}, ["24 hours"], 180),
            _q("q2", "When do the new capital requirements take effect?", {"r02": 2}, ["1 July 2027"], 180),
            _q("q3", "Which firms were fined for late filings this year?", {"r03": 2}, ["Nordvale Payments"], 180),
            _q("q4", "Has the guidance on outsourcing to cloud providers changed?", {"r04": 2}, ["exit plan"], 180),
            _q("q5", "What penalties apply to unlicensed crypto custody?", {"r05": 2}, ["5% of annual turnover"], 180),
        ],
    },
}

BACKENDS: dict[str, dict[str, Any]] = {
    "keyword": {"label": "Keyword index (BM25)", "p50": 90, "cost_per_1k": 1.0,
                "about": "Exact-term matching over title and body. Fast and cheap; blind to paraphrase and to dates."},
    "semantic": {"label": "Semantic index", "p50": 240, "cost_per_1k": 4.0,
                 "about": "Matches meaning (concept expansion) rather than words. Ignores publication date."},
    "hybrid_fresh": {"label": "Hybrid + freshness", "p50": 330, "cost_per_1k": 6.0,
                     "about": "Keyword and semantic rankings fused, then boosted by recency."},
    "serp_proxy": {"label": "SERP proxy (incumbent style)", "p50": 150, "cost_per_1k": 2.0,
                   "about": "Title-only matching weighted by popularity; returns one-sentence snippets, not full text."},
}


def corpus_by_id() -> dict[str, dict[str, Any]]:
    return {d["id"]: d for d in CORPUS}


def hosts() -> set[str]:
    return {d["host"] for d in CORPUS}


def get_prospect(pid: str) -> dict[str, Any]:
    return PROSPECTS[pid]
