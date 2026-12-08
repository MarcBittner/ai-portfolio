"""Hand-labelled checks, written from reading the exports, not from running the code. Reported per class."""

from __future__ import annotations

from . import assistant, data, embed, rules
from .graph import parse

RESOLVE = [  # paraphrases that avoid the asset id
    ("what breaks if the thing that charges credit cards goes down", "payment-gw"),
    ("what depends on logins and single sign-on", "auth-svc"),
    ("what happens if the finance ledger system fails", "erp-core"),
    ("what relies on the broker that passes events", "msg-bus"),
    ("what breaks without the postgres store of orders", "orders-db"),
    ("should we keep the fax machine", "fax-server"),
    ("who relies on picking and packing", "warehouse-wms"),
    ("what depends on the online shop", "web-store"),
]
ABSTAIN = ["what is the weather in Lisbon tomorrow", "who won the football match", "write me a poem about autumn"]
IMPACT = [
    ("orders-db", {"order-api", "payment-gw", "web-store", "mobile-app", "warehouse-lake", "bi-reports"}),
    ("msg-bus", {"order-api", "erp-core", "warehouse-wms", "web-store", "mobile-app"}),
    ("erp-db", {"erp-core", "warehouse-wms", "warehouse-lake", "bi-reports"}),
    ("payment-gw", {"order-api", "web-store", "mobile-app"}),
    ("fax-server", set()),
]
ADVICE = {"erp-core": "replace", "orders-db": "replace", "erp-db": "replace", "payment-gw": "replace",
          "fax-server": "retire", "crm-legacy": "consolidate", "msg-bus": "invest", "crm-main": "keep",
          "bi-reports": "keep"}


def _cell(rows: list[tuple[str, bool]]) -> dict:
    return {"correct": sum(ok for _, ok in rows), "total": len(rows), "misses": [n for n, ok in rows if not ok]}


def run() -> dict:
    g = parse(**data.exports())
    advice = {r["id"]: r["action"] for r in rules.recommend(g)}
    classes = {
        "find the asset from a paraphrase": _cell([(q, assistant.resolve(g, q)["asset"] == want) for q, want in RESOLVE]),
        "abstain on off-topic questions": _cell([(q, assistant.resolve(g, q)["asset"] is None) for q in ABSTAIN]),
        "impact set from the graph": _cell([(x, set(g.impact(x)) == want) for x, want in IMPACT]),
        "recommended action": _cell([(x, advice[x] == want) for x, want in ADVICE.items()]),
    }
    floors = {"find the asset from a paraphrase": 0.75, "abstain on off-topic questions": 1.0,
              "impact set from the graph": 1.0, "recommended action": 1.0}
    gate = all(c["correct"] >= floors[k] * c["total"] for k, c in classes.items())
    return {"backend": embed.backend(), "classes": classes, "floors": floors, "gate": gate}


if __name__ == "__main__":
    report = run()
    print("embeddings:", report["backend"])
    for name, c in report["classes"].items():
        print(f"{name}: {c['correct']}/{c['total']} misses={c['misses']}")
    print("gate:", "PASS" if report["gate"] else "FAIL")
    raise SystemExit(0 if report["gate"] else 1)
