"""Append-only, hash-chained log, plus replay: recompute every preview from what was recorded."""

import copy

from . import preview

GENESIS = "0" * 64


class Log:
    def __init__(self):
        self.entries: list[dict] = []

    def add(self, kind: str, actor: str, data: dict) -> dict:
        prev = self.entries[-1]["hash"] if self.entries else GENESIS
        e = {"seq": len(self.entries) + 1, "kind": kind, "actor": actor,
             "data": copy.deepcopy(data), "prev": prev}
        e["hash"] = preview.digest(e)
        self.entries.append(e)
        return e


def replay(entries: list[dict]) -> dict:
    prev, previews, confirmed, problems = GENESIS, {}, set(), []
    recomputed = 0
    for e in entries:
        body = {k: v for k, v in e.items() if k != "hash"}
        if e["prev"] != prev or preview.digest(body) != e["hash"]:
            problems.append(f"entry {e['seq']}: the record was changed after it was written")
        prev = e["hash"]
        d = e["data"]
        if e["kind"] == "preview":
            p = d["preview"]
            again = preview.build(p["order"], p["quote"], p["account"])
            recomputed += 1
            if again["hash"] != p["hash"]:
                problems.append(f"entry {e['seq']}: preview does not recompute from its inputs")
            previews[d["preview_id"]] = p
        elif e["kind"] == "confirmed":
            p = previews.get(d["preview_id"])
            if not p or p["hash"] != d["hash"] or not p["allowed"]:
                problems.append(f"entry {e['seq']}: confirmation has no matching allowed preview")
            confirmed.add(d["preview_id"])
        elif e["kind"] == "order" and d["preview_id"] not in confirmed:
            problems.append(f"entry {e['seq']}: order sent without a confirmation")
    orders = [e["data"]["preview_id"] for e in entries if e["kind"] == "order"]
    if len(orders) != len(set(orders)):
        problems.append("one confirmation produced more than one order")
    return {"ok": not problems, "entries": len(entries), "previews_recomputed": recomputed,
            "orders": len(orders), "problems": problems}
