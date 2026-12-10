"""Review workflow: every flag needs a reviewer decision before sign-off, and every step is audited."""

import hashlib
import json
import threading
import time
import uuid
from collections import OrderedDict

from .data import suggestion
from .rules import RULES, check_document, claims

MAX_REVIEWS = 300
_reviews: OrderedDict[str, dict] = OrderedDict()
_lock = threading.RLock()


class Refused(Exception):
    pass


def _digest(prev: str, event: dict) -> str:
    return hashlib.sha256((prev + json.dumps(event, sort_keys=True)).encode()).hexdigest()


def _log(review: dict, actor: str, action: str, detail: str) -> None:
    prev = review["audit"][-1]["hash"] if review["audit"] else ""
    event = {"seq": len(review["audit"]) + 1, "at": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()),
             "actor": actor, "action": action, "detail": detail}
    review["audit"].append({**event, "hash": _digest(prev, event)})


def verify_audit(events: list[dict]) -> bool:
    prev = ""
    for e in events:
        if _digest(prev, {k: v for k, v in e.items() if k != "hash"}) != e["hash"]:
            return False
        prev = e["hash"]
    return True


def create(title: str, text: str) -> dict:
    checked = check_document(text)
    for c in checked:
        c["suggestion"] = suggestion(c["text"]) if c["findings"] else ""
        c["decision"] = None
    review = {"id": uuid.uuid4().hex[:12], "title": title, "claims": checked, "status": "in review", "audit": []}
    _log(review, "system", "submitted", f"{title}: {len(checked)} claims")
    for c in checked:
        for f in c["findings"]:
            _log(review, "checker", "flagged", f"claim {c['n'] + 1}, rule {f['section']} {f['title']}")
    with _lock:
        _reviews[review["id"]] = review
        while len(_reviews) > MAX_REVIEWS:
            _reviews.popitem(last=False)
    return review


def get(review_id: str) -> dict:
    with _lock:
        return _reviews[review_id]


def _revised(review: dict, override: dict[int, str | None] | None = None) -> str:
    override = override or {}
    lines = []
    for c in review["claims"]:
        d = c["decision"]
        text = c["text"]
        if d and d["action"] == "rewrite":
            text = d["text"]
        elif d and d["action"] == "remove":
            text = None
        text = override.get(c["n"], text)
        if text:
            lines.append(text)
    return "\n".join(lines)


def check_rewrite(review: dict, n: int, text: str) -> list[dict]:
    document = _revised(review, {n: text})
    wanted = set(claims(text))
    return [f for c in check_document(document) if c["text"] in wanted for f in c["findings"]]


def decide(review_id: str, n: int, action: str, reviewer: str, text: str = "", reason: str = "") -> dict:
    with _lock:
        review = get(review_id)
        if review["status"] != "in review":
            raise Refused("This flyer is already signed off.")
        if not 0 <= n < len(review["claims"]) or not review["claims"][n]["findings"]:
            raise Refused("Only a flagged claim needs a decision.")
        claim = review["claims"][n]
        if action == "rewrite":
            if not text.strip():
                raise Refused("Write the replacement wording first.")
            left = check_rewrite(review, n, text.strip())
            if left:
                why = ", ".join(f"{f['section']} {f['title']}" for f in left)
                _log(review, reviewer, "rewrite refused", f"claim {n + 1} still breaks {why}")
                raise Refused(f"The new wording still breaks: {why}.")
            claim["decision"] = {"action": "rewrite", "text": text.strip(), "by": reviewer}
            _log(review, reviewer, "rewrote", f"claim {n + 1}: {text.strip()}")
        elif action == "remove":
            claim["decision"] = {"action": "remove", "by": reviewer}
            _log(review, reviewer, "removed", f"claim {n + 1}")
        elif action == "waive":
            hard = [f for f in claim["findings"] if not RULES[f["rule"]]["waivable"]]
            if hard:
                why = ", ".join(f"{f['section']} {f['title']}" for f in hard)
                _log(review, reviewer, "waiver refused", f"claim {n + 1}: {why}")
                raise Refused(f"Rule {why} cannot be waived. Rewrite or remove the claim.")
            if len(reason.strip()) < 15:
                raise Refused("A waiver needs a written reason (at least 15 characters).")
            claim["decision"] = {"action": "waive", "reason": reason.strip(), "by": reviewer}
            _log(review, reviewer, "waived", f"claim {n + 1}: {reason.strip()}")
        else:
            raise Refused("Unknown action.")
        return review


def approve(review_id: str, reviewer: str) -> dict:
    with _lock:
        review = get(review_id)
        if review["status"] != "in review":
            raise Refused("This flyer is already signed off.")
        open_claims = [c["n"] + 1 for c in review["claims"] if c["findings"] and not c["decision"]]
        if open_claims:
            listed = ", ".join(map(str, open_claims))
            _log(review, reviewer, "sign-off refused", f"open claims: {listed}")
            raise Refused(f"Sign-off blocked. Claims still open: {listed}.")
        # Removing or rewriting one claim can take away wording another claim relied on.
        waived = {(c["decision"]["action"] == "waive", c["text"], f["rule"])
                  for c in review["claims"] if c["decision"] for f in c["findings"]}
        final = _revised(review)
        broken = [f"{f['section']} {f['title']}" for c in check_document(final) for f in c["findings"]
                  if (True, c["text"], f["rule"]) not in waived]
        if broken:
            listed = ", ".join(sorted(set(broken)))
            _log(review, reviewer, "sign-off refused", f"revised flyer breaks {listed}")
            raise Refused(f"Sign-off blocked. The revised flyer breaks: {listed}.")
        review["status"] = "approved"
        review["final_text"] = final
        _log(review, reviewer, "approved", "text locked, sha256 " + hashlib.sha256(final.encode()).hexdigest()[:16])
        return review
