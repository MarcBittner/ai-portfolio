"""LLM rule-matcher through the shared gateway: retrieval offers three rules, the model picks one,
code turns the rule into a label. A reply that is not exactly one offered rule id is discarded, and
the answering tier is reported so a small fallback model is never passed off as a large one.
"""

import json
import os
import re
import threading
import time
import urllib.error
import urllib.request

from .classifiers import retrieve
from .data import BASE_CASES, Case
from .evaluate import POLICY
from .rulebook import RULE_BY_ID

CALIBRATION_IDS = ("C001", "C011", "C014", "C033", "C039", "C053", "C067", "C073")
SYSTEM = "You match products to the single best rule. Reply with the rule id only, for example R4."
_RULE_ID = re.compile(r"\bR(\d{1,2})\b", re.I)


def gateway_url() -> str:
    return os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")


def candidate_rules(title: str, desc: str) -> list[str]:
    return [r for r, _ in retrieve(title, desc, 3)]


def build_prompt(title: str, desc: str) -> str:
    rules = "\n".join(f"{r}: {RULE_BY_ID[r].name}. {RULE_BY_ID[r].text}" for r in candidate_rules(title, desc))
    return f"Rules:\n{rules}\n\nProduct: {title}. {desc}\n\nWhich rule applies best? Rule id:"


def parse_rule(text: str, offered: list[str]) -> str | None:
    found = {f"R{m}" for m in _RULE_ID.findall(text)} & set(offered)
    return found.pop() if len(found) == 1 else None


def chat(system: str, prompt: str, visitor: str, max_tokens: int = 6) -> dict:
    req = urllib.request.Request(
        gateway_url() + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                      {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor}, method="POST")
    with urllib.request.urlopen(req, timeout=90) as r:  # noqa: S310 - operator-set URL
        return json.loads(r.read().decode())


def classify_text(title: str, desc: str, visitor: str = "") -> dict:
    out = {"label": None, "tier": "unconfigured", "model": "", "note": "", "raw": "", "ms": 0}
    if not gateway_url():
        out["note"] = "LLM_GATEWAY_URL is not set; the deterministic candidates still run."
        return out
    t0 = time.perf_counter()
    try:
        d = chat(SYSTEM, build_prompt(title, desc), visitor)
    except urllib.error.HTTPError as e:
        out.update(tier="error", note=("rate limited by the gateway; try again later"
                                       if e.code == 429 else f"gateway error {e.code}"))
        return out
    except (urllib.error.URLError, OSError, ValueError, TimeoutError) as e:
        out.update(tier="error", note=f"gateway unreachable: {type(e).__name__}")
        return out
    out["ms"] = round((time.perf_counter() - t0) * 1000)
    out["tier"] = d.get("x_tier", "unknown")
    out["model"] = d.get("model", "")
    out["tier_label"] = d.get("x_label", "")
    try:
        out["raw"] = d["choices"][0]["message"]["content"].strip()[:80]
    except (KeyError, IndexError, TypeError):
        out["note"] = "gateway reply had no message"
        return out
    if out["tier"] == "offline":
        out["note"] = "gateway answered from its offline tier: no model ran, so no label is taken"
        return out
    out["rule"] = parse_rule(out["raw"], candidate_rules(title, desc))
    out["label"] = RULE_BY_ID[out["rule"]].label if out["rule"] else None
    if out["label"] is None:
        out["note"] = "reply was not exactly one offered rule id; discarded"
    return out


class Calibration:
    """Agreement of the LLM labeller with the human labels on a fixed 8-case set."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.state: dict = {"status": "idle"}

    def snapshot(self) -> dict:
        with self._lock:
            return json.loads(json.dumps(self.state))

    def start(self, visitor: str) -> bool:
        with self._lock:
            if self.state.get("status") == "running":
                return False
            self.state = {"status": "running", "done": 0, "total": len(CALIBRATION_IDS),
                          "results": [], "threshold": POLICY["min_judge_agreement"]}
        threading.Thread(target=self._work, args=(visitor,), daemon=True).start()
        return True

    def _work(self, visitor: str) -> None:
        by_id = {c.id: c for c in BASE_CASES}
        results = []
        for cid in CALIBRATION_IDS:
            c: Case = by_id[cid]
            r = classify_text(c.title, c.description, visitor)
            results.append({"id": cid, "title": c.title, "gold": c.gold, **r,
                            "agree": r["label"] == c.gold})
            with self._lock:
                self.state["done"] = len(results)
                self.state["results"] = results
            if r["tier"] in ("offline", "unconfigured", "error"):
                break
        usable = [r for r in results if r["label"]]
        agree = sum(r["agree"] for r in results)
        tiers = sorted({r["tier"] for r in results})
        with self._lock:
            done = len(results) == len(CALIBRATION_IDS) and len(usable) > 0
            self.state.update(
                status="done" if done else "unavailable", tiers=tiers,
                agreement=round(agree / len(CALIBRATION_IDS), 3) if done else None,
                passed=bool(done and agree / len(CALIBRATION_IDS) >= POLICY["min_judge_agreement"]),
                note=None if done else (results[-1]["note"] if results else "no calls made"))


CALIBRATION = Calibration()
