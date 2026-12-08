"""Offline eval: plain BM25 top-5 vs the agent, on 3 labelled topics plus abstain and false-positive guards."""

import json
import math
import sys
from hashlib import sha256

from noisecut.corpus import BY_ID, PAGES, TOPICS
from noisecut.engine import Engine, search

OFF_CORPUS = ["how do I renew a passport", "what is the capital of mongolia"]
GATE = {"agent_noise_max": 0.0, "agent_recall_min": 1.0, "agent_mrr_min": 1.0,
        "spam_caught_min": 1.0, "dup_folded_min": 1.0, "stale_dropped_min": 1.0,
        "listicle_kept_min": 1.0, "abstain_min": 1.0}


def _metrics(ids: list[str], topic: str) -> dict:
    kinds = [BY_ID[i].kind for i in ids]
    good = [k == "original" for k in kinds]
    total = sum(p.kind == "original" and p.topic == topic for p in PAGES)
    return {"returned": len(ids),
            "precision_at_3": round(sum(good[:3]) / 3, 3),
            "noise_at_5": round(1 - sum(good[:5]) / len(good[:5]), 3) if good else 0.0,
            "recall_at_5": round(sum(good[:5]) / total, 3),
            "mrr": round(next((1 / (r + 1) for r, g in enumerate(good) if g), 0.0), 3)}


def run(eng: Engine) -> dict:
    rows = []
    for t in TOPICS:
        res = search(eng, t.query)
        rows.append({"topic": t.id, "query": t.query,
                     "baseline": _metrics([p.id for p in eng.baseline(t.query)], t.id),
                     "agent": _metrics([r["id"] for r in res["results"]][:5], t.id),
                     "dropped": {d["id"]: d["kind"] for d in res["dropped"]},
                     "kept": [r["id"] for r in res["results"]]})
    drops = {d: k for r in rows for d, k in r["dropped"].items()}
    kept = {i for r in rows for i in r["kept"]}

    def frac(kind: str, label: str) -> dict:
        ids = [p.id for p in PAGES if p.kind == kind]
        n = sum(drops.get(i) == label for i in ids)
        return {"hit": n, "of": len(ids), "rate": round(n / len(ids), 3)}

    listicles = ["pb-4", "sd-4", "hp-4"]
    abstained = sum(search(eng, q)["status"] == "abstained" for q in OFF_CORPUS)
    classes = {
        "spam caught": frac("spam", "spam"),
        "copies folded": frac("syndicated", "duplicate"),
        "stale dropped": frac("stale", "stale"),
        "listicle-titled originals kept": {"hit": sum(i in kept for i in listicles),
                                            "of": 3, "rate": round(sum(i in kept for i in listicles) / 3, 3)},
        "off-corpus questions abstained": {"hit": abstained, "of": len(OFF_CORPUS),
                                           "rate": round(abstained / len(OFF_CORPUS), 3)},
    }
    avg = lambda side, k: round(math.fsum(r[side][k] for r in rows) / len(rows), 3)
    summary = {side: {k: avg(side, k) for k in ("precision_at_3", "noise_at_5", "recall_at_5", "mrr")}
               for side in ("baseline", "agent")}
    checks = {
        "agent noise@5 at most": summary["agent"]["noise_at_5"] <= GATE["agent_noise_max"],
        "agent recall@5 at least": summary["agent"]["recall_at_5"] >= GATE["agent_recall_min"],
        "agent MRR at least": summary["agent"]["mrr"] >= GATE["agent_mrr_min"],
        "agent beats baseline on noise": summary["agent"]["noise_at_5"] < summary["baseline"]["noise_at_5"],
        "spam caught": classes["spam caught"]["rate"] >= GATE["spam_caught_min"],
        "copies folded": classes["copies folded"]["rate"] >= GATE["dup_folded_min"],
        "stale dropped": classes["stale dropped"]["rate"] >= GATE["stale_dropped_min"],
        "listicle originals kept": classes["listicle-titled originals kept"]["rate"] >= GATE["listicle_kept_min"],
        "abstains off-corpus": classes["off-corpus questions abstained"]["rate"] >= GATE["abstain_min"],
    }
    body = {"topics": rows, "summary": summary, "classes": classes}
    return {**body, "checks": checks, "passed": all(checks.values()),
            "digest": sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:12],
            "note": "Synthetic pages labelled by construction: a regression guard for the filters, not a benchmark."}


def main() -> int:
    r = run(Engine())
    print(f"{'topic':<11}{'':<9}{'P@3':>6}{'noise@5':>9}{'recall@5':>10}{'MRR':>6}")
    for row in r["topics"]:
        for side in ("baseline", "agent"):
            m = row[side]
            print(f"{row['topic']:<11}{side:<9}{m['precision_at_3']:>6}{m['noise_at_5']:>9}"
                  f"{m['recall_at_5']:>10}{m['mrr']:>6}")
    for k, v in r["classes"].items():
        print(f"{k:<34}{v['hit']}/{v['of']}")
    for k, ok in r["checks"].items():
        print(("PASS " if ok else "FAIL ") + k)
    print("digest", r["digest"])
    return 0 if r["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
