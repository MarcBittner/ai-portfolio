"""Community issue triage through the shared LLM gateway.

The model only picks one of the failures the matrix actually found and phrases the reply. A pick outside that list is dropped
in favour of keyword matching, and a reply stating a number that is not in the facts is replaced by a template.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request

MAX_TOKENS = 160
TIMEOUT = 100

KEYWORDS = {
    "storage": ("volume", "multi-attach", "pvc", "claim", "attachments", "storageclass"),
    "security": ("security context", "forbidden", "runasuser", "scc", "podsecurity"),
    "images": ("imagepull", "registry", "offline", "no internet", "air"),
    "arch": ("exec format", "arm", "raspberry", " pi "),
    "tls": ("certificate", "cert", "tls", "https"),
    "ingress": ("ingress", "404", "unreachable"),
    "api": ("no matches for kind", "autoscal", "hpa", "apiversion"),
    "memory": ("oom", "insufficient memory", "memory"),
    "requests": ("resource", "autopilot", "requests"),
}
PROFILE_WORDS = {
    "aks": ("aks", "azure"), "eks": ("eks", "aws"), "autopilot": ("autopilot", "gke"), "openshift": ("openshift", " oc "),
    "airgap": ("offline", "air-gap", "no internet"), "k3s": ("k3s", "raspberry"),
}

SYSTEM = ("You triage issues for a self-hosted Helm chart. Pick the one candidate that explains the issue. Reply in exactly two lines:\n"
          "PICK: <one capital letter from the candidate list>\nREPLY: <two short friendly sentences to the reporter saying the cause and the fix>\n"
          "Do not add numbers that are not in the candidates.")


def _score(text: str, c: dict) -> int:
    t = f" {text.lower()} "
    return 2 * sum(w in t for w in KEYWORDS.get(c["check"], ())) + 3 * sum(w in t for w in PROFILE_WORDS.get(c["profile"], ()))


def keyword_pick(text: str, candidates: list[dict]) -> dict:
    return max(candidates, key=lambda c: _score(text, c))


def shortlist(text: str, candidates: list[dict], n: int = 4) -> list[dict]:
    unique: dict = {}
    for c in sorted(candidates, key=lambda c: -_score(text, c)):
        unique.setdefault((c["profile"], c["check"]), c)
    return list(unique.values())[:n]


def template(c: dict) -> str:
    fix = "Setting these values fixes it:" if c["fix"] else "This needs a change in the chart:"
    return f"Thanks for the report. On {c['profile_name']}: {c['why']} {fix}"


def grounded(reply: str, facts: str) -> bool:
    return bool(reply.strip()) and len(reply) <= 700 and set(re.findall(r"\d+", reply)) <= set(re.findall(r"\d+", facts))


def parse(reply: str) -> tuple[str, str]:
    pick = re.search(r"PICK:\s*[\[(*]*([A-D])\b", reply)
    if pick:
        text = re.search(r"REPLY:\s*(.+)", reply, re.S)
        return pick.group(1), (text.group(1).strip() if text else "")
    # small models often answer "A: <reply>" instead of the two-line form
    bare = re.match(r"\s*([A-D])[:.)]\s*(.*?)(?=\n\s*[A-D][:.)]|\Z)", reply, re.S)
    return (bare.group(1), bare.group(2).strip()) if bare else ("", "")


def _gateway(prompt: str, visitor: str) -> tuple[str, str, str]:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    req = urllib.request.Request(
        url, data=json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}],
                              "max_tokens": MAX_TOKENS}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
        body = json.loads(resp.read())
    return (body["choices"][0]["message"]["content"].strip(), str(body.get("x_tier", "")), str(body.get("x_label", "")))


def _result(c: dict, reply: str, tier: str, label: str, picked_by: str) -> dict:
    return {"match": c, "reply": reply, "tier": tier, "label": label, "picked_by": picked_by}


def triage(issue: str, candidates: list[dict], visitor: str = "") -> dict:
    fallback = keyword_pick(issue, candidates)

    def offline(why: str) -> dict:
        return _result(fallback, template(fallback), "offline", why, "keyword match")

    if not os.environ.get("LLM_GATEWAY_URL"):
        return offline("deterministic template (no gateway configured)")
    by_id = dict(zip("ABCD", shortlist(issue, candidates), strict=False))
    listing = "\n".join(f"{i}: {c['profile_name']}. {c['why']}" for i, c in by_id.items())
    try:
        raw, tier, label = _gateway(f"Issue: {issue}\n\nCandidates:\n{listing}", visitor)
    except urllib.error.HTTPError as exc:
        return offline(("gateway busy or over its allowance" if exc.code == 429 else f"gateway error {exc.code}") + ": deterministic template")
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return offline("gateway unreachable: deterministic template")
    if tier == "offline":
        return offline(label or "gateway offline tier: deterministic template")
    pick, reply = parse(raw)
    if pick not in by_id:
        return _result(fallback, template(fallback), tier, f"{label}: model picked no listed cause, keyword match and template shown",
                       "keyword match")
    c = by_id[pick]
    if not grounded(reply, listing + issue):
        return _result(c, template(c), tier, f"{label}: reply rejected (empty or stated a number not in the facts), template shown", "model")
    return _result(c, reply, tier, label, "model")
