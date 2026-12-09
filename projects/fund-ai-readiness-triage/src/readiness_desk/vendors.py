"""Vendor terms review against hard requirements. A claim counts only with a sentence behind it."""

import re

REQUIREMENTS = {
    "no_training": "Does not train on firm data",
    "retention": "Deletes prompts within 30 days",
    "sso": "Supports single sign-on",
    "audit_log": "Keeps an exportable audit log",
}

VENDORS = {
    "quillnote": {
        "name": "Quillnote Research (fictional)",
        "terms": (
            "Customer content is never used to train our models. "
            "Prompts and outputs are deleted after 30 days. "
            "SAML single sign-on is included on the enterprise plan. "
            "Administrators can export an audit log of all queries."
        ),
    },
    "deskpilot": {
        "name": "DeskPilot AI (fictional)",
        "terms": (
            "We may use submitted content to improve and train our services unless you opt out in writing. "
            "Data is retained for as long as your account is active. "
            "Single sign-on is on our roadmap. "
            "Usage analytics are available in the dashboard."
        ),
    },
    "ledgerlens": {
        "name": "LedgerLens (fictional)",
        "terms": (
            "We do not train models on your data. "
            "Files are retained for 90 days and then purged. "
            "Okta and Entra single sign-on are supported. "
            "A full audit trail can be exported as CSV."
        ),
    },
}

TOPIC = {
    "no_training": r"train",
    "retention": r"retain|retention|delet|purg",
    "sso": r"single sign|saml|\bsso\b",
    "audit_log": r"audit|analytics|\blog",
}


def verdict_for(req: str, sentence: str) -> str:
    s = sentence.lower()
    if req == "no_training":
        no = re.search(r"never used .*train|(do|does|will) not (use .* to )?train", s)
        return "met" if no and "unless" not in s else "not_met"
    if req == "retention":
        days = re.search(r"(\d+) days", s)
        return "met" if days and int(days.group(1)) <= 30 else "not_met"
    if req == "sso":
        return "not_met" if re.search(r"roadmap|planned|coming|not ", s) else "met"
    return "met" if re.search(r"audit", s) and "export" in s else "not_met"


def sentences(terms: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", terms) if s.strip()]


def review(terms: str, reply: dict | None = None) -> dict:
    """Rules give a verdict per requirement; the model can only turn a pass into a question."""
    lines = sentences(terms)
    rows = {}
    for req, label in REQUIREMENTS.items():
        hit = next((s for s in lines if re.search(TOPIC[req], s, re.I)), "")
        rows[req] = {"req": req, "label": label, "quote": hit,
                     "status": verdict_for(req, hit) if hit else "silent", "note": ""}
    rejected = []
    answers = (reply or {}).get("answers")
    if reply is not None and not isinstance(answers, list):
        rejected.append("reply has no answers list")
        answers = []
    for a in (answers or [])[:8]:
        if not isinstance(a, dict) or a.get("req") not in rows:
            rejected.append("answer for an unknown requirement")
            continue
        row, n, met = rows[a["req"]], a.get("n"), a.get("met")
        if type(n) is not int or not 1 <= n <= len(lines):
            if met is True:
                rejected.append(f"{a['req']}: claimed met without a sentence in the terms")
            continue
        if met is False and row["status"] == "met":
            row.update(status="check", note=f"model disagrees, citing: {lines[n - 1]}")
        elif met is True and row["status"] != "met":
            row["note"] = "model read it as met; the rules did not, and the rules win"
    out = list(rows.values())
    passed = all(r["status"] == "met" for r in out)
    failed = any(r["status"] in ("not_met", "silent") for r in out)
    overall = "PASS" if passed else "FAIL" if failed else "LEGAL_REVIEW"
    return {"rows": out, "overall": overall, "rejected": rejected}
