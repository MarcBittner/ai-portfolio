"""Monthly cost per design option. Every price is a planning figure the visitor can change."""
import math

PRICES = {
    "credit_pack_usd": ("Copilot Credit pack, 25,000 credits, per month", 200.0),
    "credit_payg_usd": ("Copilot Credit, pay as you go, each", 0.01),
    "search_basic_usd": ("Azure AI Search Basic unit, per month", 75.0),
    "search_s1_usd": ("Azure AI Search Standard S1 unit, per month", 250.0),
    "small_in_usd": ("Small model, per million input tokens", 0.15),
    "small_out_usd": ("Small model, per million output tokens", 0.6),
    "large_in_usd": ("Large model, per million input tokens", 2.5),
    "large_out_usd": ("Large model, per million output tokens", 10.0),
    "pages_usd": ("Document Intelligence, per 1,000 pages", 10.0),
    "workflow_usd": ("Logic Apps action, each", 0.000025),
    "hosting_usd": ("App hosting and monitoring, per month", 90.0),
    "ptu_usd": ("Provisioned throughput unit, reserved, per month", 260.0),
}
DEFAULTS = {k: v for k, (_, v) in PRICES.items()}
MIN_PTU, WORKDAYS, IN_TOKENS, OUT_TOKENS, PEAK = 15, 21, 4000, 500, 3
STUDIO, FOUNDRY, DOCS = "Copilot Studio agent", "Foundry agent with AI Search", "Document Intelligence and Logic Apps"


def requests(c: dict) -> int:
    return int(c["users"] * c["questions_per_user_day"] * WORKDAYS)


def _line(name: str, kind: str, usd: float, how: str) -> dict:
    return {"name": name, "kind": kind, "usd": round(usd, 2), "how": how}


def _tokens(c: dict, p: dict, n: int, small_share: float) -> dict:
    small = (IN_TOKENS * p["small_in_usd"] + OUT_TOKENS * p["small_out_usd"]) / 1e6
    large = (IN_TOKENS * p["large_in_usd"] + OUT_TOKENS * p["large_out_usd"]) / 1e6
    usd = n * (small_share * small + (1 - small_share) * large)
    return _line("Model tokens", "Azure consumption", usd,
                 f"{n:,} requests, {small_share:.0%} on the small model")


def options(c: dict, prices: dict | None = None, small_share: float = 0.7) -> list[dict]:
    p = {**DEFAULTS, **(prices or {})}
    n, pages = requests(c), c["pages_per_month"]
    out = []

    billed = 0 if c["audience"] == "customers" else c["m365_share"] / 100
    per_request = 7 if c["writes"] != "none" or c["system"] == "Business Central" else 2
    credits = math.ceil(n * per_request * (1 - billed))
    packs = math.ceil(credits / 25000) * p["credit_pack_usd"]
    payg = credits * p["credit_payg_usd"]
    plan, usd = ("credit packs", packs) if packs < payg else ("pay as you go", payg)
    lines = [_line("Copilot Credits", "Licensing", usd, f"{credits:,} credits, {plan}")]
    if pages:
        lines.append(_line("Document reading", "Azure consumption", pages / 1000 * p["pages_usd"], f"{pages:,} pages"))
    out.append({"name": STUDIO, "lines": lines, "fits": c["task"] in ("answers", "chat", "actions"),
                "why": "Low code, quick to build. Cost follows Copilot Credits; licensed Microsoft 365 Copilot "
                       "users are not billed for internal use."})

    units = max(1, math.ceil(c["documents_gb"] / 15))
    tier, unit = ("Basic", p["search_basic_usd"]) if c["documents_gb"] <= 15 else ("S1", p["search_s1_usd"])
    if tier == "S1":
        units = max(1, math.ceil(c["documents_gb"] / 160))
    lines = [_tokens(c, p, n, small_share),
             _line("Azure AI Search", "Capacity", units * unit, f"{units} {tier} unit, {c['documents_gb']} GB"),
             _line("Hosting and monitoring", "Azure consumption", p["hosting_usd"], "fixed")]
    if pages:
        lines.append(_line("Document reading", "Azure consumption", pages / 1000 * p["pages_usd"], f"{pages:,} pages"))
    out.append({"name": FOUNDRY, "lines": lines, "fits": c["task"] in ("answers", "chat", "actions"),
                "why": "Full control of retrieval, models and permissions. Needs developers to build and run it."})

    steps = max(pages, n) * 12
    lines = [_line("Document reading", "Azure consumption", pages / 1000 * p["pages_usd"], f"{pages:,} pages"),
             _line("Workflow actions", "Azure consumption", steps * p["workflow_usd"], f"{steps:,} actions"),
             _tokens(c, p, pages // 10, small_share),
             _line("Hosting and monitoring", "Azure consumption", p["hosting_usd"], "fixed")]
    out.append({"name": DOCS, "lines": lines, "fits": c["task"] == "documents",
                "why": "Reads fields from documents and moves them on. Not built for open questions."})

    for o in out:
        o["monthly"] = round(sum(x["usd"] for x in o["lines"]), 2)
        o["yearly"] = round(o["monthly"] * 12, 2)
    return out


def capacity(c: dict, prices: dict | None = None, small_share: float = 0.7) -> dict:
    p = {**DEFAULTS, **(prices or {})}
    n = requests(c)
    per_minute = math.ceil(n * (IN_TOKENS + OUT_TOKENS) * PEAK / (WORKDAYS * 8 * 60))
    usd = _tokens(c, p, n, small_share)["usd"]
    floor = MIN_PTU * p["ptu_usd"]
    times = math.ceil(floor / usd) if usd else 0
    advice = ("Stay on pay as you go." if usd < floor else
              "Ask for a provisioned throughput sizing before committing.")
    return {"peak_tokens_per_minute": per_minute, "payg_tokens_usd": usd, "provisioned_floor_usd": round(floor, 2),
            "times_to_break_even": times, "advice": advice}


def recommend(found: list[dict]) -> dict:
    fitting = [o for o in found if o["fits"]] or found
    return min(fitting, key=lambda o: o["monthly"])
