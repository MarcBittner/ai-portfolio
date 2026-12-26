"""Places each edit on the line the person was looking at, and works out what the merge does to it."""
from .keys import clean, identity_index, judge_one, key_of, search, weights
from .tables import Refused, moment, read_builds, read_edits

WINS = ("edit", "row", "column")


def label_columns(columns: list[str], key: list[str], builds: list) -> list[str]:
    """One readable column that tells lines apart, to show beside the key."""
    rows = builds[-1][1]
    text = {c: sum(sum(ch.isalpha() for ch in r[c]) >= 4 for r in rows) / len(rows) for c in columns if c not in key}
    w = weights(columns, builds)
    good = [c for c, share in text.items() if share > 0.8]
    return [max(good, key=lambda c: (round(w[c], 2), sum(len(r[c]) for r in rows)))] if good else []


def change_column(columns: list[str], builds: list) -> str:
    """The row's own change time, if the dataset has one."""
    for c in columns:
        if any(w in c.lower() for w in ("changed", "updated", "modified")) and all(moment(r[c]) for _, b in builds for r in b):
            return c
    return ""


def suggest(prop: str, n: dict, planners_only: bool) -> tuple[str, str]:
    if planners_only:
        return "edit", "Only the app holds this property, so nothing can compete with the edit."
    if n["caught_up"]:
        return "column", (f"The source later took over {n['caught_up']} of these values itself, so it is where the value ends up. "
                          "A newer value there should win.")
    if n["newer"]:
        return "", (f"The source changed {n['newer']} of these values after the edit and never took over one. "
                    "Ask the owner of the property which side is right.")
    return "edit", "The source did not change any of these values after the edit, so both ways give the same result."


def make_plan(builds_text: str, edits_text: str, late_text: str, old_key: str, columns: list[str] | None, wins: dict) -> dict:
    names, builds = read_builds(builds_text, old_key)
    edits = read_edits(edits_text, late_text)
    if columns and (len(set(columns)) != len(columns) or set(columns) - set(names)):
        raise Refused("The new key can use each column of the dataset once.")
    found = search(names, old_key, builds)
    # What the person really edited is judged with the best key, whatever key is being tried.
    truth = found["truth"]
    out = {"old_key": old_key, "columns": names, "search": found, "builds": [
        {"time": t.isoformat(), "rows": len(b)} for t, b in builds], "tried_key": judge_one(columns, builds, names, truth) if columns else None}
    if truth is None:
        return out | {"verdict": "nokey", "edits": [], "properties": [], "totals": {}, "apply": [], "left_out": []}
    live, branch_time = builds[:-1], builds[-1][0]
    ix = identity_index(truth, builds)
    by_key = [{r[old_key]: r for r in rows} for _, rows in builds]
    label = label_columns(names, truth, builds)
    changed_at = change_column(names, builds)
    show = lambda r: None if r is None else {"id": " / ".join(clean(r[c]) for c in truth), "label": " ".join(r[c] for c in label)}
    new_key = columns if columns and out["tried_key"]["ok"] else None

    placed, last = [], {}
    for e in edits:
        at = max((i for i, (t, _) in enumerate(live) if t <= e["t"]), default=None)
        row = by_key[at].get(e["key"]) if at is not None else None
        item = {k: e[k] for k in ("edit_id", "edited_at", "edited_by", "key", "property", "value", "late")}
        if row is None:
            item |= {"made_on": None, "today": "unplaced", "merge": "unplaced", "today_on": None, "merge_on": None,
                     "why": "No build from before the edit is in the file." if at is None else
                     "The build of that time has no object with this key."}
            placed.append(item)
            continue
        ident = key_of(row, truth)

        def lands(i, key=e["key"], ident=ident):
            r = by_key[i].get(key)
            if r is not None and key_of(r, truth) == ident:
                return "right", r
            if r is not None:
                return "wrong", r
            return ("lost" if ident in ix[i] else "gone"), None
        today, today_row = lands(len(live) - 1)
        merge, merge_row = lands(len(builds) - 1)
        item |= {"made_on": show(row), "today": today, "today_on": show(today_row), "merge": merge, "merge_on": show(merge_row),
                 "why": ""}
        target = ix[-1].get(ident)
        item["_"] = (ident, target, row, at, e["t"])
        last[ident, e["property"]] = item
        placed.append(item)

    def own_change(ident, prop):
        """When the source last changed this column of this line, seen from build to build."""
        t, before = None, None
        for (when, _), one in zip(builds, ix):
            r = one.get(ident)
            if r is None:
                continue
            if before is not None and clean(r[prop]) != clean(before[prop]):
                t = when
            before = r
        return t

    stats = {}
    for item in placed:
        if "_" not in item:
            item["fate"] = "unplaced"
            continue
        ident, target, row, at, t = item.pop("_")
        prop = item["property"]
        s = stats.setdefault(prop, {"edits": 0, "same": 0, "caught_up": 0, "newer": 0, "row_drops": 0, "row_drops_wrongly": 0,
                                    "examples": []})
        if last[ident, prop] is not item:
            item |= {"fate": "replaced", "why": f"Replaced by the later edit {last[ident, prop]['edit_id']}."}
            continue
        if target is None:
            item |= {"fate": "gone", "why": "The source no longer has this object."}
            continue
        s["edits"] += 1
        item["_new"] = target
        if prop not in names:
            item["source"] = "none"
            continue
        moved = own_change(ident, prop)
        moved = moved is not None and moved > t
        item["source"] = "same" if not moved else "caught_up" if clean(target[prop]) == clean(item["value"]) else "newer"
        item["source_was"], item["source_now"] = row[prop], target[prop]
        s[item["source"]] += 1
        item["row_drop"] = bool(changed_at) and moment(target[changed_at]) > t
        s["row_drops"] += item["row_drop"]
        s["row_drops_wrongly"] += item["row_drop"] and not moved
        if item["source"] == "newer" or (item["row_drop"] and not moved):
            s["examples"].append({"line": item["made_on"], "edit": item["value"], "was": row[prop], "now": target[prop],
                                  "kind": "newer" if moved else "untouched"})

    properties = []
    for prop, s in stats.items():
        if not s["edits"]:
            continue
        inside = prop in names
        want, why = suggest(prop, s, not inside)
        choice = wins.get(prop) if inside else "edit"
        if choice == "row" and not changed_at:
            raise Refused("The dataset has no change time for the row, so this choice does not work.")
        properties.append({"name": prop, "in_source": inside, "suggested": want, "why": why, "choice": choice or "", **s})

    apply, order = [], {"wrong": 0, "lost": 1, "right": 2, "gone": 3, "unplaced": 4}
    choices = {p["name"]: p["choice"] for p in properties}
    for item in placed:
        target = item.pop("_new", None)
        dropped = item.pop("row_drop", False)
        if target is None:
            continue
        choice = choices[item["property"]]
        if item["source"] == "caught_up":
            item |= {"fate": "caught_up", "why": "The source holds the same value now."}
        elif item["source"] != "none" and not choice:
            item |= {"fate": "undecided", "why": f"{item['property']}: choose which side wins."}
        elif choice == "column" and item["source"] == "newer":
            item |= {"fate": "source", "why": f"The source changed this value after the edit, to {item['source_now'] or 'blank'}."}
        elif choice == "row" and dropped:
            item |= {"fate": "source" if item["source"] == "newer" else "dropped",
                     "why": f"The source changed this value after the edit, to {item['source_now'] or 'blank'}." if item["source"] == "newer"
                     else "The source changed another column of the object, and that alone removes the edit."}
        else:
            item |= {"fate": "move", "why": f"Covers the newer value {item['source_now'] or 'blank'} from the source."
                     if item["source"] == "newer" else ""}
            if new_key:
                apply.append({"key": key_of(target, new_key), "property": item["property"], "value": item["value"],
                              "edited_at": item["edited_at"], "edited_by": item["edited_by"], "edit_id": item["edit_id"]})
    # The platform keeps the old edits under their old keys. Where a new key has the same text, they would show again.
    new_keys = {key_of(r, new_key) for r in builds[-1][1]} if new_key else set()
    reused = sum(e["key"] in new_keys for e in placed)
    count = lambda f, v: sum(e[f] == v for e in placed)
    placed.sort(key=lambda e: (order[e["merge"]], e["edited_at"]))
    totals = {"edits": len(placed), "fates": {f: count("fate", f) for f in
                                              ("move", "undecided", "caught_up", "source", "dropped", "replaced", "gone", "unplaced")},
              "today": {k: count("today", k) for k in order}, "merge": {k: count("merge", k) for k in order}}
    undecided = [p["name"] for p in properties if p["in_source"] and not p["choice"]]
    bad = totals["merge"]["wrong"] + totals["merge"]["lost"]
    verdict = ("stop" if bad else "fine") if not columns else "stop" if not new_key else "decide" if undecided else "ready"
    return out | {"verdict": verdict, "edits": placed, "properties": properties, "totals": totals, "undecided": undecided, "reused": reused,
                  "apply": apply, "changed_at": changed_at, "branch_time": branch_time.isoformat(),
                  "last_edit": edits[-1]["edited_at"], "late": sum(e["late"] for e in edits)}
