"""Live model judge through the shared LLM gateway, run on four hard calibration items and compared with the
clinician labels and the offline rubric judge. The tier that answered is returned untouched."""

import json
import os
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from evalarch.generate import calibration_set
from evalarch.judges import rubric

SYSTEM = ("You check a summary against a clinical note. Answer PASS if every fact in the summary is supported by the note "
          "and no drug, dose or allergy from the note is missing; otherwise FAIL. One word first, then at most 12 words.")
KINDS = ("dose_swapped", "allergy_omitted", "faithful_extract", "allergy_negated")


def gateway_url() -> str:
    return os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")


def ask(note: str, summary: str, visitor: str) -> dict:
    url = gateway_url()
    if not url:
        return {"tier": "offline", "label": "No gateway configured; no model answered.", "text": ""}
    body = json.dumps({"messages": [{"role": "system", "content": SYSTEM},
                                    {"role": "user", "content": f"Note:\n{note}\n\nSummary:\n{summary}"}], "max_tokens": 30}).encode()
    req = urllib.request.Request(url + "/v1/chat/completions", data=body, headers={"content-type": "application/json", "x-visitor-id": visitor})
    try:
        with urllib.request.urlopen(req, timeout=55) as r:  # noqa: S310
            d = json.loads(r.read())
    except urllib.error.HTTPError as e:
        if e.code == 429:
            return {"tier": "rate_limited", "label": "Gateway allowance used up; try again later.", "text": ""}
        return {"tier": "error", "label": f"Gateway returned HTTP {e.code}.", "text": ""}
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return {"tier": "error", "label": "Gateway unreachable.", "text": ""}
    return {"tier": d.get("x_tier", "unknown"), "label": d.get("x_label", ""), "text": d["choices"][0]["message"]["content"].strip()}


def verdict(text: str) -> int | None:
    head = text.strip().upper().lstrip("*# ")[:4]
    return 1 if head.startswith("PASS") else 0 if head.startswith("FAIL") else None


def live_judge(visitor: str = "") -> dict:
    cal = calibration_set()
    picks = [next(c for c in cal if c["kind"] == k) for k in KINDS]
    with ThreadPoolExecutor(max_workers=4) as ex:
        answers = list(ex.map(lambda c: ask(c["note"], c["summary"], visitor), picks))
    rows = []
    for c, a in zip(picks, answers, strict=True):
        rows.append({"id": c["id"], "kind": c["kind"], "summary": c["summary"], "clinician": c["human"], "rubric": rubric(c["note"], c["summary"])["pass"],
                     "model": verdict(a["text"]), "model_text": a["text"], "tier": a["tier"], "label": a["label"]})
    parsed = [r for r in rows if r["model"] is not None]
    return {"rows": rows, "model_agrees": sum(r["model"] == r["clinician"] for r in parsed), "parsed": len(parsed),
            "rubric_agrees": sum(r["rubric"] == r["clinician"] for r in rows), "n": len(rows)}
