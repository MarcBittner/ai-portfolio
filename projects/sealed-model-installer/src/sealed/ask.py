"""A security reviewer's question, answered from the report only.

Code picks the claim and its evidence. The model only phrases them, and its reply is kept only if it cites evidence
it was given and states no number that is not in that evidence. A question the report does not cover is declined.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request

TOPICS = {
    "data-stays": r"\b(data|leaves?|egress|exfiltrat\w*|outbound|internet|structures|assays?)\b",
    "partner-keys": r"\b(keys?|encrypt\w*|kms|at rest)\b",
    "authentic-software": r"\b(digests?|tamper\w*|authentic\w*|supply chain|checksums?|images?|weights|exactly)\b",
    "no-vendor-access": r"\b(access|log ?in|remote|backdoor|ssh|support session|admin)\b",
    "no-phone-home": r"\b(telemetry|phone[ -]home|report\w* back|analytics|usage|tracking|metrics)\b",
}
# Asked about often, but nothing in an install report can answer them.
OUT_OF_SCOPE = r"\b(soc ?2|hipaa|gdpr|iso ?27001|certif\w*|penetration|pentest|insurance|price|pricing|cost|uptime|sla|accura\w*|retention|breach)\b"

SYSTEM = ("You explain install evidence to a pharma security reviewer using only the report facts given. At most two short sentences. "
          "The verdict is already shown to the reader: do not answer yes or no, only say what the evidence recorded. "
          "Cite the evidence ids you used in square brackets, like [E3]. Add no fact or number that is not given.")
TIMEOUT = 45
_NEGATION = r"\b(no|not|never|none|nothing|without|refused|off|inside|only)\b"
MIN_OVERLAP = 0.7


def _words(text: str) -> list[str]:
    return [w[:5] for w in re.findall(r"[a-z]{4,}", text.lower())]


def route(question: str) -> str | None:
    q = question.lower()
    if re.search(OUT_OF_SCOPE, q):
        return None
    scores = {cid: len(re.findall(p, q)) for cid, p in TOPICS.items()}
    # the narrower topics win a tie with the broad data question
    best = max(scores, key=lambda c: (scores[c], c != "data-stays"))
    return best if scores[best] else None


def grounded(reply: str, facts: str, ids: list[str]) -> bool:
    # "yes" to "can you log in?" and "yes" to "is access blocked?" mean opposite things, so the model never gives one
    if re.match(r"\W*(yes|no)\b[,.:!]", reply, re.I):
        return False
    cited = re.findall(r"\[(E\d+)\]", reply)
    if not reply.strip() or len(reply) > 600 or not cited or not set(cited) <= set(ids):
        return False
    # a citation alone does not stop invention: most words must come from the evidence, and a "nothing happened" fact must stay negative
    said, known = _words(reply), set(_words(facts))
    if not said or sum(w in known for w in said) / len(said) < MIN_OVERLAP:
        return False
    if re.search(_NEGATION, facts, re.I) and not re.search(_NEGATION, reply, re.I):
        return False
    strip = lambda s: re.sub(r"\[?\bE\d+\b\]?", "", s)  # noqa: E731
    return set(re.findall(r"\d+", strip(reply))) <= set(re.findall(r"\d+", strip(facts)))


def _gateway(prompt: str, visitor: str) -> tuple[str, str, str]:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    payload = {"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}], "max_tokens": 90}
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers={"content-type": "application/json", "x-visitor-id": visitor})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
        body = json.loads(resp.read())
    return body["choices"][0]["message"]["content"].strip(), str(body.get("x_tier", "")), str(body.get("x_label", ""))


def answer(question: str, report: dict, visitor: str = "", use_model: bool = True) -> dict:
    cid = route(question)
    if cid is None:
        return {"claim": None, "answered": False, "citations": [], "source": "rule", "verdict": "Not covered",
                "text": "The install report does not cover that. Send it to the security contact rather than relying on a guess."}
    claim = next(c for c in report["body"]["claims"] if c["id"] == cid)
    rows = {e["id"]: e for e in report["body"]["evidence"]}
    ids = claim["evidence"][-4:]
    facts = f"Claim: {claim['statement']} Result: {'holds' if claim['holds'] else 'does NOT hold'}.\n" + "\n".join(f"[{i}] {rows[i]['text']}" for i in ids)
    verdict = f"{'Verified' if claim['holds'] else 'NOT verified'}: {claim['statement']}"
    template = " ".join(f"{rows[i]['text']} [{i}]" for i in ids[-2:])
    out = {"claim": cid, "answered": True, "verdict": verdict, "citations": ids, "text": template, "source": "template (no model configured)"}
    if not use_model or not os.environ.get("LLM_GATEWAY_URL"):
        return out
    try:
        text, tier, label = _gateway(f"{facts}\nQuestion: {question[:300]}", visitor)
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return out | {"source": "template (model busy or unreachable)"}
    if tier == "offline" or not text:
        return out | {"source": "template (gateway offline tier)"}
    if not grounded(text, facts, ids):
        return out | {"source": "template (model reply rejected: not supported by the evidence)"}
    return out | {"text": text, "citations": sorted(set(re.findall(r"E\d+", text)) & set(ids)), "source": f"model: {label or tier}"}
