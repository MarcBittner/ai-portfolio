import json
from datetime import datetime, timedelta

STAMP = "%Y-%m-%dT%H:%M"
SLOTS = {"banner": "Announcement banner", "buy_box": "Product buy box", "cart": "Cart drawer offer"}
ITEMS = {
    "melts-30": {"name": "Calm Melts, 30 count", "price": 28.00, "selling_plan": True},
    "melts-duo": {"name": "Calm Melts launch duo", "price": 48.00, "selling_plan": False},
    "tin": {"name": "Travel tin", "price": 8.00, "selling_plan": False},
}


def default_plan():
    def swap(i, slot, label, start, end, item=None, pct=0):
        return {"id": i, "slot": slot, "label": label, "start": start, "end": end, "item": item, "pct": pct}

    return {
        "swaps": [
            swap("sale-banner", "banner", "Winter sale: 20% off Calm Melts",
                 "2027-01-08T09:00", "2027-01-12T00:00", pct=20),
            swap("sale-price", "buy_box", "Sale price on the 30 count",
                 "2027-01-08T10:00", "2027-01-12T00:00", "melts-30", 20),
            swap("duo-launch", "buy_box", "Launch duo takes over the buy box", "2027-01-11T09:00", None, "melts-duo"),
            swap("tin-offer", "cart", "Add a travel tin", "2027-01-08T09:00", "2027-01-14T00:00", "tin"),
        ],
        "plans_added": [],
    }


def when(text):
    return datetime.strptime(text, STAMP) if text else None


def nice(t):
    return t.strftime("%a %b %-d, %-I:%M %p")


def active(swaps, t):
    on = {}
    for s in swaps:
        if when(s["start"]) <= t and (not s["end"] or t < when(s["end"])):
            on.setdefault(s["slot"], []).append(s)
    for found in on.values():
        found.sort(key=lambda s: s["start"])
    return on


def has_plan(item, plans_added):
    return ITEMS[item]["selling_plan"] or item in plans_added


def preview(plan, at):
    t = when(at)
    on = active(plan["swaps"], t)
    top = {slot: found[-1] for slot, found in on.items()}
    box = top.get("buy_box")
    item = box["item"] if box else "melts-30"
    pct = box["pct"] if box else 0
    cart = top.get("cart")
    return {
        "at": nice(t),
        "banner": top["banner"]["label"] if "banner" in top else "Free shipping over $40",
        "product": ITEMS[item]["name"],
        "was": ITEMS[item]["price"],
        "price": round(ITEMS[item]["price"] * (100 - pct) / 100, 2),
        "subscribe": has_plan(item, plan["plans_added"]),
        "cart": f'{cart["label"]} (${ITEMS[cart["item"]]["price"]:.2f})' if cart else None,
    }


def check(plan):
    swaps, found = plan["swaps"], {}

    def add(key, kind, title, why, fix, start, end):
        if key in found and found[key]["until"] == start.strftime(STAMP):
            found[key]["until"] = end.strftime(STAMP) if end else None
        elif key not in found:
            found[key] = {"id": key, "kind": kind, "title": title, "why": why, "fix": fix,
                          "from": start.strftime(STAMP), "until": end.strftime(STAMP) if end else None}

    edges = sorted({when(s[k]) for s in swaps for k in ("start", "end") if s[k]})
    for i, t in enumerate(edges):
        nxt = edges[i + 1] if i + 1 < len(edges) else None
        on = active(swaps, t)
        for slot, live in on.items():
            if len(live) > 1:
                old, new = live[-2], live[-1]
                add(f'overlap:{old["id"]}:{new["id"]}', "overlap", f"Two swaps fight over the {SLOTS[slot].lower()}",
                    f'"{old["label"]}" is still on when "{new["label"]}" starts. Only the later one shows.',
                    f'End "{old["label"]}" when the next one starts', t, nxt)
        box = on.get("buy_box", [None])[-1]
        banner = on.get("banner", [None])[-1]
        if banner and banner["pct"] and (box["pct"] if box else 0) != banner["pct"]:
            add(f'promise:{banner["id"]}:{box["id"] if box else "none"}', "promise",
                "The banner promises a price the product page does not give",
                f'Banner says {banner["pct"]}% off; the buy box gives {box["pct"] if box else 0}% off.',
                "Put the banner's discount on the shown product" if box else "Start the discount with the banner",
                t, nxt)
        if box and not has_plan(box["item"], plan["plans_added"]):
            add(f'plan:{box["item"]}', "plan", "Subscribe and save disappears",
                f'{ITEMS[box["item"]]["name"]} has no selling plan, so the theme has no subscription option to show.',
                "Attach the selling plan to this product", t, nxt)
    for s in swaps:
        if not s["end"]:
            add(f'noend:{s["id"]}', "noend", "A swap with no way back",
                f'"{s["label"]}" has no end time, so it stays until someone edits the live theme.',
                "End it seven days after it starts", when(s["start"]), None)
    out = sorted(found.values(), key=lambda f: (f["from"], f["id"]))
    for f in out:
        f["window"] = nice(when(f["from"])) + (" to " + nice(when(f["until"])) if f["until"] else " onward")
    return out


def fix(plan, finding_id):
    plan = json.loads(json.dumps(plan))
    by_id = {s["id"]: s for s in plan["swaps"]}
    kind, *rest = finding_id.split(":")
    if finding_id not in {f["id"] for f in check(plan)}:
        raise ValueError("finding_id: no such open finding")
    if kind == "overlap":
        by_id[rest[0]]["end"] = by_id[rest[1]]["start"]
    elif kind == "noend":
        by_id[rest[0]]["end"] = (when(by_id[rest[0]]["start"]) + timedelta(days=7)).strftime(STAMP)
    elif kind == "plan":
        plan["plans_added"].append(rest[0])
    else:
        banner, box = by_id[rest[0]], by_id.get(rest[1])
        if box:
            box["pct"] = banner["pct"]
            return plan
        later = [s for s in plan["swaps"] if s["slot"] == "buy_box" and s["pct"] == banner["pct"]
                 and banner["start"] < s["start"] and (not banner["end"] or s["start"] < banner["end"])]
        if later:
            min(later, key=lambda s: s["start"])["start"] = banner["start"]
        else:
            open_from = next(f["from"] for f in check(plan) if f["id"] == finding_id)
            open_to = next(f["until"] for f in check(plan) if f["id"] == finding_id)
            plan["swaps"].append({"id": f"price-{len(plan['swaps'])}", "slot": "buy_box", "label": "Sale price",
                                  "item": "melts-30", "start": open_from, "end": open_to, "pct": banner["pct"]})
    return plan


LIQUID = """{% comment %} Scheduled swap. Times are US Eastern. Preview on an unpublished theme first. {% endcomment %}
<scheduled-swap>
  {%- for block in section.blocks -%}
    <div data-start="{{ block.settings.start }}" data-end="{{ block.settings.end }}" {{ block.shopify_attributes }}
      hidden>
      {{ block.settings.text }}
    </div>
  {%- endfor -%}
</scheduled-swap>
<script>
  customElements.define('scheduled-swap', class extends HTMLElement {
    connectedCallback() {
      const parts = new Intl.DateTimeFormat('sv-SE', { timeZone: 'America/New_York',
        dateStyle: 'short', timeStyle: 'short' }).format(new Date()).replace(' ', 'T');
      const live = [...this.children]
        .filter((c) => c.dataset.start <= parts && (!c.dataset.end || parts < c.dataset.end));
      if (live.length) live.sort((a, b) => a.dataset.start.localeCompare(b.dataset.start)).at(-1).hidden = false;
    }
  });
</script>
{% schema %}
{
  "name": "Scheduled swap",
  "blocks": [{ "type": "swap", "name": "Swap", "settings": [
    { "type": "text", "id": "text", "label": "Text" },
    { "type": "text", "id": "start", "label": "Start (YYYY-MM-DDTHH:MM, Eastern)" },
    { "type": "text", "id": "end", "label": "End" }
  ] }],
  "presets": [{ "name": "Scheduled swap" }]
}
{% endschema %}
"""


def release(plan):
    open_findings = check(plan)
    lines = [f'Release notes, {"NOT READY: " + str(len(open_findings)) + " open" if open_findings else "ready"}', ""]
    rows = sorted(plan["swaps"], key=lambda s: s["start"])
    for s in rows:
        end = nice(when(s["end"])) if s["end"] else "no end"
        lines.append(f'- {SLOTS[s["slot"]]}: {s["label"]} | {nice(when(s["start"]))} to {end} (Eastern)')
    lines += ["", "Test on the preview theme, phone and desktop:"]
    edges = sorted({s[k] for s in rows for k in ("start", "end") if s[k]})
    lines += [f"[ ] {nice(when(e))}: banner, price, subscribe option, cart, one-time and subscription order"
              for e in edges]
    lines += ["", "Rollback: remove the block or set its end to now, then reload and check the price in the cart."]
    return {"notes": "\n".join(lines), "liquid": LIQUID}
