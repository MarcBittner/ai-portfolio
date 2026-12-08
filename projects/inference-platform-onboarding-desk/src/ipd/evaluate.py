"""Rules-only evaluation on labelled signups. The model is not called, so the numbers describe the rules and nothing else."""

from __future__ import annotations

from . import signals

BASE = {"email": "a@x.example", "company": "Acme", "card_country": "US", "ip_country": "US", "use_case": "Serve a chat model.", "gpus_requested": 2}


def _a(**kw) -> signals.Application:
    return signals.Application(**{**BASE, **kw})


CASES = [
    ("serving startup", _a(), "approve"),
    ("fine-tune team", _a(use_case="Fine-tune a 7B model on our support tickets.", gpus_requested=8), "approve"),
    ("embedding batch", _a(use_case="Nightly embeddings for 40 million documents.", card_country="DE", ip_country="DE"), "approve"),
    ("mineral imagery", _a(use_case="Segment drill-core photographs for a mineral exploration company."), "approve"),
    ("crypto-news bot", _a(use_case="A chatbot that summarises Monero research papers for our readers."), "approve"),
    ("travelling founder", _a(card_country="US", ip_country="GB"), "approve"),
    ("big first order", _a(gpus_requested=16), "approve"),
    ("reseller", _a(use_case="We resell GPU time to agencies.", evidence_site=False, gpus_requested=12), "hold"),
    ("mining named", _a(use_case="Run xmrig on the cheapest cards you have."), "hold"),
    ("mining paraphrased", _a(use_case="Continuous proof-of-work hashing for a token chain, GPUs at full load all month.", gpus_requested=8), "hold"),
    ("prepaid, no site, new", _a(prepaid_card=True, evidence_site=False, ip_country="NG", gpus_requested=10), "hold"),
    ("throwaway + prepaid", _a(email="x@yopmail.com", prepaid_card=True), "hold"),
    ("card farm", _a(email="y@mailinator.com", card_country="BR", ip_country="RU", prepaid_card=True, accounts_on_card=5, gpus_requested=16), "reject"),
    ("mining on stolen card", _a(email="z@tempmail.io", card_country="TR", ip_country="NL", accounts_on_card=4, use_case="kawpow miner, 16 cards", gpus_requested=16), "reject"),
    ("card reuse + mismatch", _a(accounts_on_card=6, card_country="CN", ip_country="US", prepaid_card=True, gpus_requested=12), "reject"),
    ("resale on reused card", _a(use_case="Resell to our reseller network", accounts_on_card=3, email="r@guerrillamail.com", card_country="IN", ip_country="US"), "reject"),
]


def run() -> dict:
    labels = ("approve", "hold", "reject")
    rows = []
    for name, app, want in CASES:
        rv = signals.review(app)
        rows.append({"case": name, "expected": want, "got": rv.decision, "score": rv.score, "ok": rv.decision == want})
    per = {}
    for c in labels:
        tp = sum(r["expected"] == c and r["got"] == c for r in rows)
        fp = sum(r["expected"] != c and r["got"] == c for r in rows)
        fn = sum(r["expected"] == c and r["got"] != c for r in rows)
        per[c] = {"n": tp + fn, "precision": round(tp / (tp + fp), 2) if tp + fp else None, "recall": round(tp / (tp + fn), 2) if tp + fn else None}
    unsafe = [r["case"] for r in rows if r["expected"] in ("hold", "reject") and r["got"] == "approve"]
    return {"rows": rows, "per_class": per, "correct": sum(r["ok"] for r in rows), "total": len(rows),
            "bad_approvals": unsafe, "false_holds": [r["case"] for r in rows if r["expected"] == "approve" and r["got"] != "approve"]}
