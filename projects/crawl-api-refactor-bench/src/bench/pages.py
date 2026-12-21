"""Deterministic catalogue pages. Static pages carry the data in the HTML; script pages carry it in a JSON block
that a real browser would build into the DOM (the case Selenium is for)."""
import json
import random

KINDS = ("static", "script")


def make_page(i: int) -> dict:
    r = random.Random(i)
    items = [
        {
            "sku": f"SKU-{i:04d}-{n:02d}",
            "name": f"Item {r.randint(100, 999)} {r.choice(['lamp', 'desk', 'chair', 'shelf', 'rug'])}",
            "price": round(r.uniform(5, 400), 2),
            "stock": r.choice(["in", "in", "low", "out"]),
        }
        for n in range(40)
    ]
    kind = "script" if i % 4 == 3 else "static"
    nav = "".join(f'<li><a href="/c/{k}">cat {k}</a></li>' for k in range(30))
    if kind == "static":
        rows = "".join(
            f'<div class="item" data-sku="{x["sku"]}"><h3 class="name">{x["name"]}</h3>'
            f'<span class="price">${x["price"]:.2f}</span><span class="stock">{x["stock"]}</span></div>'
            for x in items
        )
        body = f'<ul class="nav">{nav}</ul><main id="list">{rows}</main>'
    else:
        data = json.dumps(items)
        script = f'<script type="application/json" id="data">{data}</script>'
        body = f'<ul class="nav">{nav}</ul><main id="list"></main>{script}'
    html = f"<html><head><title>Catalogue page {i}</title></head><body>{body}<footer>{'x' * 600}</footer></body></html>"
    return {"id": i, "kind": kind, "html": html, "truth": items}


def corpus(n: int = 120) -> list[dict]:
    return [make_page(i) for i in range(n)]
