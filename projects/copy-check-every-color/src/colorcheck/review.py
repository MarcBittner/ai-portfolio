"""The whole check for one color choice: verdicts, what moved, the same words twice, and the shoppers' questions."""

import hashlib
import json

from . import check, correct, facts, reach

TODAY = "Monday, January 4, 2027"
QUESTIONS = (("fiber", "Is it all cotton?"), ("shrink", "Will it shrink?"), ("opacity", "Is it see-through?"),
             ("label", "Does it have a scratchy label?"), ("sport", "Does it keep me dry at sport?"),
             ("origin", "Where is it made?"))
TODOS = {"sport": "No test for moisture on the fact sheet. Ask the product team, or leave it out."}
LIVE = (check.FINE, check.CORRECTED)


def stamp(data) -> str:
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()[:10]


def pages(extra: str | None):
    garment, voice, drafts = facts.shirt(), facts.voice(), facts.drafts()
    on_sale = garment["always_on_sale"] + ([extra] if extra else [])
    shops = facts.shops()
    results = {sid: check.check_page(garment, shop, voice, on_sale,
                                     [p for p in drafts["pieces"] if p["shop"] == sid])
               for sid, shop in shops.items()}
    return garment, shops, voice, drafts, on_sale, results


def moved(extra, results, bare) -> str:
    def fabric_stops(pages_):
        return sum(any(c["topic"] == "fiber" and not c["ok"] for c in r["claims"])
                   for rs in pages_.values() for r in rs)

    without = fabric_stops(bare)
    if not extra:
        return f"No extra color on sale: {without or 'no'} pieces are stopped for the fabric."
    other = {r["id"]: (r["verdict"], r["after"]) for rs in bare.values() for r in rs}
    changed = sum((r["verdict"], r["after"]) != other[r["id"]] for rs in results.values() for r in rs)
    return (f"With {extra}: {changed} {'piece' if changed == 1 else 'pieces'} changed. "
            f"Without it: {without or 'none'} for the fabric.")


def pair(shops, results) -> dict | None:
    """The same words, fine on a page for one color and stopped on a page for all."""
    every = [r for rs in results.values() for r in rs]
    for ok in every:
        if shops[ok["shop"]]["page"] != "color" or ok["verdict"] != check.FINE:
            continue
        for claim in (c for c in ok["claims"] if c["topic"] == "fiber" and c["ok"]):
            for bad in every:
                if shops[bad["shop"]]["page"] == "all" and any(
                        not c["ok"] and c["words"].lower() == claim["words"].lower() for c in bad["claims"]):
                    return {"words": claim["words"], "color": shops[ok["shop"]]["page_color"],
                            "fine": {"shop": shops[ok["shop"]]["name"], "before": ok["before"]},
                            "stopped": {"shop": shops[bad["shop"]]["name"], "before": bad["before"],
                                        "after": bad["after"], "why": bad["reasons"][0]}}
    return None


def questions(garment, shops, voice, on_sale, results) -> tuple[list, dict, list]:
    rows, todos = [], []
    sums = {side: {"right": 0, "wrong": 0, "unanswered": 0} for side in ("before", "after")}
    after_claims = [(shops[r["shop"]]["name"], r["after"], c)
                    for rs in results.values() for r in rs if r["verdict"] in LIVE
                    for s in ([r["after"]] if r["field"] == "title" else check.sentences(r["after"]))
                    for c in check.analyse(s, garment, shops[r["shop"]], voice, on_sale)]
    before_claims = [(shops[r["shop"]]["name"], r["before"], c)
                     for rs in results.values() for r in rs for c in r["claims"]]
    for topic, question in QUESTIONS:
        row = {"question": question}
        for side, claims in (("before", before_claims), ("after", after_claims)):
            found = [x for x in claims if x[2]["topic"] == topic]
            # A full sentence answers better than a few words in a title.
            found.sort(key=lambda x: (x[2]["ok"], -x[1].endswith(".")))
            state = "unanswered" if not found else "right" if found[0][2]["ok"] else "wrong"
            sums[side][state] += 1
            row[side] = {"state": state, "shop": found[0][0] if found else "", "line": found[0][1] if found else ""}
        if row["after"]["state"] == "unanswered":
            todos.append(TODOS.get(topic, f'No line answers "{question}" Add the fact to the page.'))
        rows.append(row)
    return rows, sums, todos


def sentence(counts: dict, total: int) -> str:
    def part(n, one, many):
        return f"{n} {one if n == 1 else many}"

    return (f"{counts['fine']} of {total} pieces may go live as written, "
            f"{part(counts['corrected'], 'was', 'were')} corrected, {part(counts['removed'], 'was', 'were')} removed, "
            f"{part(counts['needs_you'], 'waits', 'wait')} for you.")


def run(extra: str | None) -> dict:
    garment, shops, voice, drafts, on_sale, results = pages(extra)
    bare = pages(None)[5]
    every = [r for rs in results.values() for r in rs]
    counts = {v: sum(r["verdict"] == v for r in every)
              for v in (check.FINE, check.CORRECTED, check.REMOVED, check.NEEDS_YOU)}
    rows, sums, todos = questions(garment, shops, voice, on_sale, results)
    hand = {p["id"] for p in drafts["pieces"] if p.get("changed_by_hand")}
    keep = ("id", "field", "before", "after", "verdict", "reasons")
    return {
        "on_sale": on_sale, "counts": counts, "verdict": sentence(counts, len(every)),
        "moved": moved(extra, results, bare), "pair": pair(shops, results),
        "shops": [{"id": sid, "name": shop["name"], "summary": shop["summary"],
                   "changed": sum(r["verdict"] != check.FINE for r in results[sid]),
                   "pieces": [{**{k: r[k] for k in keep}, "by_hand": r["id"] in hand} for r in results[sid]]}
                  for sid, shop in shops.items()],
        "questions": rows, "sums": sums, "todos": todos,
        "checked": {"extra": extra, "sheet": stamp(garment), "voice": stamp(voice),
                    "rules": {sid: stamp(shop) for sid, shop in shops.items()},
                    "lines": {r["id"]: r["after"] for r in every}},
    }


def differences(extra: str | None, checked: dict) -> list[str]:
    now = run(extra)["checked"]
    named = {"extra": "the color choice", "sheet": "the fact sheet", "voice": "the brand voice",
             "rules": "a shop's rules", "lines": "a line"}
    return [words for key, words in named.items() if checked.get(key, "missing") != now[key]]


def fact(garment: dict, colors: list[str], claims: list[dict]) -> str:
    said = {"fiber": lambda: correct.fabric_line(garment, colors), "weight": lambda: correct.weight_line(garment),
            "shrink": lambda: correct.shrink_line(garment), "origin": lambda: correct.origin_line(garment),
            "label": lambda: f"Label: {garment['label']}.", "sizes": lambda: f"Sizes: {garment['sizes']}.",
            "opacity": lambda: "Not see-through."}
    found = [say() for topic, say in said.items() if any(c["topic"] == topic for c in claims)]
    return " ".join(found) or "No fact claimed."


def record(extra: str | None, when: str) -> dict:
    garment, shops, voice, drafts, on_sale, results = pages(extra)
    lines, held = [], []
    for sid, rs in results.items():
        shop = shops[sid]
        for r in rs:
            if r["verdict"] == check.NEEDS_YOU:
                held.append({"id": r["id"], "shop": shop["name"], "text": r["before"], "why": r["reasons"][0]})
            elif r["verdict"] in LIVE:
                claims = [c for s in ([r["after"]] if r["field"] == "title" else check.sentences(r["after"]))
                          for c in check.analyse(s, garment, shop, voice, on_sale)]
                lines.append({"id": r["id"], "shop": shop["name"], "field": r["field"], "text": r["after"],
                              "fact": fact(garment, reach.sold_here(shop, on_sale), claims)})
    return {"approved_at": when, "color_choice": extra or "none", "colors_on_sale": on_sale, "lines": lines,
            "held_out": held,
            "versions": {"fact_sheet": f"{garment['version']} ({stamp(garment)})", "drafts": drafts["version"],
                         "brand_voice": voice["version"],
                         "shop_rules": {s["name"]: f"{s['version']} ({stamp(s)})" for s in shops.values()}},
            "feed": feed(garment, shops, lines),
            "feed_for": " and ".join(s["name"] for s in shops.values() if s["mark_ai_titles"])}


def feed(garment: dict, shops: dict, lines: list[dict]) -> dict:
    """A product feed for the shops that want AI-written text marked: one row for the color that was written."""
    rows = []
    for shop in (s for s in shops.values() if s["mark_ai_titles"]):
        mine = [line for line in lines if line["shop"] == shop["name"]]
        marked = {"digital_source_type": "trained_algorithmic_media"}
        row = {"id": f"{garment['id']}-{shop['page_color'].lower()}", "item_group_id": garment["id"],
               "color": shop["page_color"]}
        for line in mine:
            if line["field"] == "title":
                row["structured_title"] = {**marked, "content": line["text"]}
        body = " ".join(line["text"] for line in mine if line["field"] != "title")
        row["structured_description"] = {**marked, "content": body}
        rows.append(row)
    return {"products": rows}
