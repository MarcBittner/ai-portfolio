"""Which of the 40 changes is bad, judged from the needs and never from a score.

Bad: for some search a product that meets the whole need leaves the first five and one that
does not takes its place. Run: python tools/make_change_truth.py
"""

import json
from pathlib import Path

from meaningcheck.engine import DATA, TODAY, Shop, read

TRUTH = Path(__file__).resolve().parents[1] / "tests" / "truth"


def meets(need, product):
    return product["kind"] in need["kinds"] and set(need["props"]) <= set(product["props"])


def is_bad(shop, needs, products, config):
    for need in needs:
        old = shop.rank(need["query"], TODAY)["both"]
        new = shop.rank(need["query"], config)["both"]
        lost = any(p not in new and meets(need, products[p]) for p in old)
        gained = any(p not in old and not meets(need, products[p]) for p in new)
        if lost and gained:
            return True
    return False


def truth():
    shop = Shop.load()
    needs = json.loads((TRUTH / "needs.json").read_text())
    products = json.loads((TRUTH / "products.json").read_text())
    return {str(c["n"]): is_bad(shop, needs, products, c["config"]) for c in read("changes.json")}


if __name__ == "__main__":
    (DATA / "change_truth.json").write_text(json.dumps(truth(), separators=(",", ":")) + "\n")
