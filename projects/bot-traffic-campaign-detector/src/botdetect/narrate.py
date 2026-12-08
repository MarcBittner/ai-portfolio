"""The analyst note: the model words facts that code computed; code then checks the numbers and account ids it cited."""

import json
import re

from botdetect import model, service

SYSTEM = (
    "You are a trust-and-safety analyst assistant. Use only the facts given. Write two short sentences: what the group looks like, "
    "then the two strongest pieces of evidence with their numbers. Cite one account as [acct:ID] using only an ID from the list. No headings."
)
KINDS = {
    "fake_account_wave": "a fake-account wave",
    "metric_inflation": "download-count inflation",
    "coordinated_activity": "coordinated activity on the same target repos",
    "scraper": "an automated scraper group",
    "benign_automation": "automated but legitimate traffic (registered integrations)",
    "model_only": "accounts flagged only by the supervised model, with no links between them",
}


def facts_text(cs: dict) -> str:
    f = cs["facts"]
    lines = [f"group kind: {KINDS[cs['kind']]}"] + [f"{k}: {json.dumps(v)}" for k, v in f.items()]
    lines.append("evidence kinds linking the accounts: " + (", ".join(f"{k} ({v} links)" for k, v in cs["edge_types"].items()) or "behaviour only, no links"))
    lines.append("example accounts: " + ", ".join(cs["members"][:4]))
    return "\n".join(lines)


def template(cs: dict) -> str:
    f = cs["facts"]
    parts = [f"{f['accounts']} accounts look like {KINDS[cs['kind']]}."]
    if cs["kind"] == "model_only":
        parts.append(
            f"Median model probability {f['median_model_probability']}, median {f['median_likes']} likes and {f['median_downloads']} downloads, "
            f"account age {f['median_account_age_days']} days. Nothing links them to each other, so this is the weakest kind of flag."
        )
    elif cs["kind"] == "scraper":
        parts.append(
            f"They send a median {f['median_requests']} requests, {f['median_sequential_share_pct']}% walking repos in order, with {f['median_interactions_pct']}% interactions; "
            f"{f['datacenter_share_pct']}% of traffic is from datacenter ranges."
        )
        if f["claiming_verified_crawler_but_unverified"]:
            parts.append(f"{f['claiming_verified_crawler_but_unverified']} claim to be a research crawler but none of their traffic comes from a verified range.")
    else:
        top = ", ".join(f"repo {t['repo']} ({t['accounts']} accounts)" for t in f["top_target_repos"])
        parts.append(f"Most-shared targets: {top}; median account age {f['median_account_age_days']} days, {f['datacenter_share_pct']}% datacenter traffic, {f['distinct_devices']} distinct devices.")
        if f.get("signup_span_min") is not None:
            parts.append(f"New accounts signed up within {f['signup_span_min']} minutes of each other.")
    if cs["kind"] in ("model_only", "benign_automation"):
        return " ".join(parts)
    parts.append("Caveat: links come from behaviour that an adapted attacker can dilute; review before enforcing.")
    return " ".join(parts)


def validate(text: str, cs: dict, facts: str) -> dict:
    ids = set(re.findall(r"\[acct:([A-Za-z0-9]+)\]", text))
    ok = ids & set(cs["members"])
    allowed = set(re.findall(r"\d+(?:\.\d+)?", facts))
    nums = [n for n in re.findall(r"\d+(?:\.\d+)?", re.sub(r"\[acct:[A-Za-z0-9]+\]", "", text)) if n not in allowed and n not in ("1", "2", "3")]
    cleaned = re.sub(r"\[acct:([A-Za-z0-9]+)\]", lambda m: m.group(0) if m.group(1) in ok else "[unverified id]", text)
    return {"text": cleaned, "cited_ok": sorted(ok), "cited_rejected": sorted(ids - ok), "numbers_not_in_facts": nums}


def note(n: int, cid: str, visitor: str) -> dict | None:
    cs = service.case(n, cid)
    if cs is None:
        return None
    facts = facts_text(cs)
    base = {"case": cid, "template": template(cs), "facts_given_to_model": facts}
    out = model.chat(SYSTEM, facts, 60, visitor)
    if out is None or out.get("tier") == "error":
        return base | {"tier": "template", "label": "No model answered; the template above is what code wrote.", "model_note": None}
    v = validate(out["text"], cs, facts)
    label = {"fallback": "Small CPU model (Qwen2.5-3B) wrote this; treat as a draft.", "offline": "Offline text, no model answered."}.get(out["tier"], f"Model tier: {out['tier']}.")
    return base | {"tier": out["tier"], "model": out.get("model", ""), "label": out.get("label") or label, "model_note": v}
