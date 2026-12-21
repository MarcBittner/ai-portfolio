import re

from socapi import gateway
from socapi.data import REVIEWS

CHECKS = {
    "T1": "every store access in added code names the tenant",
    "A1": "every added route depends on the tenant dependency",
    "R1": "every added route declares a response model",
    "X1": "the change adds or edits a test",
}


def run_checks(diff: str) -> list[dict]:
    added = [line[1:] for line in diff.splitlines() if line.startswith("+") and not line.startswith("+++")]
    files = [line[6:] for line in diff.splitlines() if line.startswith("+++ b/")]
    routes = [i for i, line in enumerate(added) if line.lstrip().startswith("@router.")]
    access = [line for line in added if "store." in line]
    res = {
        "T1": [line for line in access if "tenant" not in line],
        "A1": [added[i] for i in routes if "Depends(tenant" not in " ".join(added[i:i + 3])],
        "R1": [added[i] for i in routes if "response_model" not in added[i]],
        "X1": [] if any(f.startswith("tests/") for f in files) else ["no file under tests/"],
    }
    return [{"id": k, "rule": CHECKS[k], "ok": not v, "offending": v} for k, v in res.items()]


def comment_by_code(checks: list[dict]) -> str:
    bad = [c for c in checks if not c["ok"]]
    if not bad:
        return "All four checks pass. Safe to hand to a human reviewer."
    return "Fix before review: " + "; ".join(f"{c['id']} ({c['rule']})" for c in bad) + "."


def comment_ok(text: str, checks: list[dict]) -> bool:
    ids = set(re.findall(r"\b[A-Z]\d\b", text))
    failing = {c["id"] for c in checks if not c["ok"]}
    approves = re.search(r"\b(lgtm|safe to merge|looks good|approve)", text, re.I)
    return ids == failing and not (failing and approves)


def review(review_id: str, visitor: str = "") -> dict:
    item = next(r for r in REVIEWS if r["id"] == review_id)
    checks = run_checks(item["diff"])
    comment, by, rejected = comment_by_code(checks), "code", False
    facts = "; ".join(f"{c['id']} {'pass' if c['ok'] else 'FAIL'}: {c['rule']}" for c in checks)
    r = gateway.chat("You review a pull request for a security product. Write a review comment of at most 60 words. Cite the check ids that failed. "
                     "Never say the change is good or safe to merge if a check failed.", item["title"] + "\n" + facts, 140, visitor)
    if r and "text" in r:
        if comment_ok(r["text"], checks):
            comment, by = r["text"], r.get("model") or r.get("tier", "model")
        else:
            rejected = True
    gate = "OK to hand to a reviewer" if all(c["ok"] for c in checks) else "BLOCKED"
    return {"id": item["id"], "title": item["title"], "diff": item["diff"], "checks": checks, "gate": gate, "comment": comment,
            "comment_by": by, "model_comment_rejected": rejected, "tier": (r or {}).get("tier", "none")}
