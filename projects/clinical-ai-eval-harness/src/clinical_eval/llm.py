"""Optional live judge check through the shared LLM gateway. The harness never needs it: the rubric
grader is the scored grader. This path shows what a model-based grader says about one case, labelled
with the tier that actually answered."""

import json
import os
import urllib.error
import urllib.request

SYSTEM = (
    "You audit a triage system. Given a synthetic patient record, the label it chose and the evidence "
    "it cited, answer with one word, SUPPORTED or UNSUPPORTED, then one short sentence of reason."
)


def gateway_url() -> str:
    return os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")


def live_judge(record: str, label: str, evidence: list[str], visitor: str = "") -> dict:
    url = gateway_url()
    if not url:
        return {"tier": "offline", "label": "No gateway configured; no model answered.", "text": ""}
    prompt = f"Record:\n{record}\n\nLabel chosen: {label}\nEvidence cited: {', '.join(evidence) or 'none'}"
    req = urllib.request.Request(
        url + "/v1/chat/completions",
        data=json.dumps(
            {
                "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}],
                "max_tokens": 120,
            }
        ).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    try:
        with urllib.request.urlopen(req, timeout=40) as r:  # noqa: S310
            d = json.loads(r.read())
    except urllib.error.HTTPError as e:
        if e.code == 429:
            return {
                "tier": "rate_limited",
                "label": "Gateway allowance used up; try again later.",
                "text": "",
            }
        return {"tier": "error", "label": f"Gateway returned HTTP {e.code}.", "text": ""}
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return {"tier": "error", "label": "Gateway unreachable.", "text": ""}
    return {
        "tier": d.get("x_tier", "unknown"),
        "label": d.get("x_label", ""),
        "text": d["choices"][0]["message"]["content"].strip(),
    }
