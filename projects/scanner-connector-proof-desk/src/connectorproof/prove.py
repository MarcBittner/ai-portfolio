"""Replays two exports through the connector and compares what it did with what really changed."""

import itertools
from collections import Counter, defaultdict

from .engine import BadInput, OldExport, dig, key_of, mask, plan, records, scanned_targets, secret_in, text, to_finding

MAX_FINDINGS = 3000
TWIN_SHARE = 0.7
PAIR_LIMIT = 40_000
MAX_KEY = 5


def steady_fields(a: list[dict], b: list[dict]) -> list[str]:
    """Fields that can tell findings apart and whose values come back in the next run. Row ids and run times do not."""
    out, constant = [], []
    for f in sorted({k for r in a + b for k in r}):
        in_a, in_b = {r.get(f, "") for r in a}, {r.get(f, "") for r in b}
        if (in_a & in_b) - {""} and len(in_a | in_b) > 1:
            out.append(f)
        elif in_a == in_b != {""}:
            constant.append(f)
    # With one and the same finding on both sides nothing differs, yet it is recognised by what it says.
    return out or constant


def twins(a: list[dict], b: list[dict], spec: dict) -> tuple[dict[int, int], int]:
    """Which finding of run 1 is which of run 2, judged by all steady fields and not by the key under test.

    Returns the pairs and how many findings sat in groups too large to compare one by one.
    """
    fields = steady_fields(a, b)
    if not fields:
        return {}, 0
    rule, asset, line = (spec["fields"].get(f) or "" for f in ("rule", "asset", "line"))
    groups: dict[tuple, tuple[list, list]] = defaultdict(lambda: ([], []))
    for side, rows in enumerate((a, b)):
        for i, r in enumerate(rows):
            groups[(r.get(rule, ""), r.get(asset, ""))][side].append(i)
    pairs: dict[int, int] = {}
    skipped = 0

    def far(i: int, j: int) -> float:
        x, y = a[i].get(line, ""), b[j].get(line, "")
        return abs(int(x) - int(y)) if x.isdecimal() and y.isdecimal() and len(x) < 10 and len(y) < 10 else 0

    for left, right in groups.values():
        # Unchanged findings first; only the rest needs the slow comparison.
        same = defaultdict(list)
        for j in right:
            same[tuple(b[j].get(f, "") for f in fields)].append(j)
        rest = []
        for i in left:
            hit = same.get(tuple(a[i].get(f, "") for f in fields))
            if hit:
                pairs[i] = hit.pop(0)
            else:
                rest.append(i)
        free = [j for js in same.values() for j in js]
        if len(rest) * len(free) > PAIR_LIMIT:
            skipped += len(rest)
            continue
        scored = []
        for i in rest:
            for j in free:
                share = sum(a[i].get(f, "") == b[j].get(f, "") for f in fields) / len(fields)
                if share >= TWIN_SHARE:
                    scored.append((-share, far(i, j), i, j))
        used_i, used_j = set(), set()
        for _, _, i, j in sorted(scored):
            if i not in used_i and j not in used_j:
                pairs[i] = j
                used_i.add(i)
                used_j.add(j)
    return pairs, skipped


def collisions(rows: list[dict], key: list[str], fields: list[str]) -> list[list[int]]:
    """Groups of different findings under one key. Rows equal in every steady field are one finding listed twice."""
    by: dict[tuple, dict[tuple, int]] = defaultdict(dict)
    for i, r in enumerate(rows):
        by[tuple(r.get(f, "") for f in key)].setdefault(tuple(r.get(f, "") for f in fields), i)
    return [list(g.values()) for g in by.values() if len(g) > 1]


def churn(a: list[dict], b: list[dict], pairs: dict[int, int], key: list[str]) -> list[tuple[int, int]]:
    return [(i, j) for i, j in pairs.items() if any(a[i].get(f, "") != b[j].get(f, "") for f in key)]


def better_keys(a: list[dict], b: list[dict], spec: dict, limit: int = 4) -> list[dict]:
    """Tries every key of up to five fields that holds the rule and the asset; best first, shorter before longer."""
    fields = steady_fields(a, b)
    base = [f for f in (spec["fields"].get("rule"), spec["fields"].get("asset")) if f]
    severity = spec["fields"].get("severity")
    pairs, _ = twins(a, b, spec)
    if not pairs:
        raise BadInput("No key can be tried, because no finding of the first export was recognised in the second.")
    # A key must not hold the severity: the same flaw can be graded anew.
    extra = [f for f in fields if f not in base and f != severity][:12]
    found = []
    for size in range(MAX_KEY - len(base) + 1):
        for more in itertools.combinations(extra, size):
            key = [*base, *more]
            lost = sum(len(g) - 1 for rows in (a, b) for g in collisions(rows, key, fields))
            moved = len(churn(a, b, pairs, key))
            found.append({"key": key, "lost": lost, "moved": moved})
        if any(not k["lost"] and not k["moved"] for k in found):
            break
    found.sort(key=lambda k: (k["lost"] + k["moved"], len(k["key"]), k["key"]))
    return found[:limit]


def where(record: dict, spec: dict, line: bool = True) -> str:
    rule, asset, path, at = (record.get(spec["fields"].get(f) or "", "")[:80] for f in ("rule", "asset", "path", "line"))
    return f"{rule or 'a finding'} in {path or asset or 'no place named'}" + (f":{at}" if line and at else "")


def changes(x: dict, y: dict, key: list[str]) -> str:
    """Which part of the key is different in the next run."""
    return ", ".join(f'{f} "{mask(x.get(f, ""))[:40]}" becomes "{mask(y.get(f, ""))[:40]}"' for f in key if x.get(f, "") != y.get(f, ""))


def prove(doc_a, doc_b, spec: dict) -> dict:
    a, b = records(doc_a, spec), records(doc_b, spec)
    if not a or not b:
        raise BadInput("Both exports need at least one finding; the proof compares one run with the next.")
    if max(len(a), len(b)) > MAX_FINDINGS:
        raise BadInput(f"The desk takes at most {MAX_FINDINGS} findings in each export. Cut both down to the same few targets.")
    fields = steady_fields(a, b)
    pairs, skipped = twins(a, b, spec)
    twin_of_b = {j: i for i, j in pairs.items()}
    checks = []

    def check(name: str, title: str, bad: int, says: str, examples: list[str] | None = None, **more):
        checks.append({"id": name, "title": title, "ok": bad == 0, "bad": bad, "says": says, "examples": (examples or [])[:3], **more})

    held = [(r, to_finding(r, spec)[1]) for r in a + b if to_finding(r, spec)[0] is None]
    level = spec["fields"].get("severity") or ""
    values = Counter(r.get(level, "") for r in a + b)
    late = sorted({r.get(level, "") for r in b} - {r.get(level, "") for r in a} - {""})
    no_level = sum(1 for _, why in held if why.startswith("severity"))
    other = [(r, why) for r, why in held if not why.startswith("severity")]
    check(
        "lands", "Every finding arrives", len(other),
        f"{len(other)} of {len(a) + len(b)} rows would be held back." if other else f"All {len(a) + len(b)} rows of both exports have the fields the platform needs.",
        [f"{where(r, spec)}: {why}" for r, why in other],
    )
    check(
        "severity", "Every severity has a translation", no_level,
        f"{no_level} findings carry a severity nobody has translated, so they are held back." if no_level else "Each value seen in the two exports is translated.",
        [f'"{v}" shows up only in the second export' for v in late if v not in spec["severity_map"]],
        values=[{"value": v, "count": n, "to": spec["severity_map"].get(v)} for v, n in sorted(values.items())],
    )

    merged = [g for rows in (a, b) for g in collisions(rows, spec["key"], fields)]
    lost = sum(len(g) - 1 for g in merged)
    shown = [f"{len(g)} findings share one key: {'; '.join(where(a[i], spec) for i in g[:3])}" for g in collisions(a, spec["key"], fields)]
    check(
        "unique", "Two findings never share a key", lost,
        f"{lost} findings would vanish behind another one with the same key." if lost else "Each finding has a key of its own in both exports.", shown,
    )
    moved = churn(a, b, pairs, spec["key"])
    blame = Counter(f for i, j in moved for f in spec["key"] if a[i].get(f, "") != b[j].get(f, ""))
    if not pairs and not skipped:
        says = "The two exports have no finding in common, so this cannot be judged. Use two runs over the same targets."
    elif skipped:
        says = f"{len(moved)} findings get a new key, and {skipped} were not compared: too many share one rule and target. Cut both exports down."
    elif moved:
        says = f"{len(moved)} findings that are still there get a new key. " + " ".join(f'"{f}" changed in {n} of them.' for f, n in blame.most_common(3))
    else:
        says = f"All {len(pairs)} findings that are in both exports keep their key."
    check(
        "stable", "A finding keeps its key in the next run", len(moved) + skipped + (not pairs and not skipped), says,
        [f"{where(a[i], spec, line=False)}: {changes(a[i], b[j], spec['key'])}" for i, j in moved], blame=dict(blame),
    )

    try:
        first, state = plan({}, doc_a, spec)
        second, _ = plan(state, doc_b, spec)
        again, _ = plan(plan(state, doc_b, spec)[1], doc_b, spec)
    except OldExport as e:
        raise BadInput(f"Are the exports swapped? {e}") from None
    done = scanned_targets(doc_b, spec)
    asset = spec["fields"].get("asset") or ""
    # What each key stood for in run 1, to judge a closure by the finding and not by the key.
    row_of = {}
    for i, r in enumerate(a):
        row_of.setdefault(key_of(r, spec), i)
    closed = [row_of[x["key"]] for x in second if x["do"] == "close"]
    unseen = [i for i in closed if done is not None and a[i].get(asset, "") not in done]
    alive = [i for i in closed if i in pairs]
    blind = len(closed) if done is None else 0
    bad_close = blind or len(unseen)
    if done is None:
        says = (f"{blind} findings would be closed, though the export does not say which targets were scanned." if blind
                else "The export does not say which targets were scanned, so nothing is closed by its absence.")
    elif unseen:
        gone = sorted({a[i].get(asset, "") for i in unseen})
        says = f"{len(unseen)} findings would be closed as fixed in {', '.join(gone[:3])}, which the second run never finished."
    elif spec["missing"] == "keep":
        says = "Missing findings always stay open, the fixed ones too. Someone has to close them by hand."
    else:
        unscanned = sum(1 for x in second if x["do"] == "leave open")
        says = f"{unscanned} findings stay open because their target was not scanned." if unscanned else "Every closed finding belongs to a target that was scanned."
    check("closing", "Nothing is closed unseen", bad_close, says, [f"{a[i].get(asset, '')}: {where(a[i], spec)}" for i in unseen])

    leaks = []
    for r in a + b:
        f, _ = to_finding(r, spec)
        kind = next((k for v in (f or {}).values() if (k := secret_in(v))), None)
        if kind:
            leaks.append((r, kind))
    masked = 0
    if spec.get("mask_secrets"):
        open_spec = {**spec, "mask_secrets": False}
        masked = sum(1 for r in a + b if any(secret_in(v) for v in (to_finding(r, open_spec)[0] or {}).values()))
    check(
        "secrets", "No secret goes into a ticket", len(leaks),
        f"{len(leaks)} rows would put a secret into a ticket in plain text." if leaks
        else (f"The secrets in {masked} rows are masked before they leave the connector." if masked else "None of the known secret patterns is in a field that is sent."),
        [f"{where(r, spec)}: {kind}" for r, kind in leaks],
    )

    count = Counter(x["do"] for x in second)
    opened = [x["row"] for x in second if x["do"] == "open"]
    order = ["stable", "unique", "closing", "severity", "secrets", "lands"]
    checks.sort(key=lambda c: order.index(c["id"]))
    return {
        "ok": all(c["ok"] for c in checks),
        "failed": sum(not c["ok"] for c in checks),
        "checks": checks,
        "replay": {
            "first_open": sum(x["do"] == "open" for x in first), "rows": [len(a), len(b)],
            "open": count["open"], "duplicates": sum(1 for j in opened if j in twin_of_b and a_known(a, twin_of_b[j], spec)),
            "close": len(closed), "wrong": len(set(alive) | set(unseen)), "left_open": count["leave open"],
            "held": count["hold"], "again": sum(x["do"] in ("open", "close", "reopen") for x in again),
        },
        "still_there": len(pairs), "not_judged": skipped,
        "scanned_at": [text(dig(d, spec["scanned_at"])) if spec.get("scanned_at") else "" for d in (doc_a, doc_b)],
        "fields": sorted({k for r in a + b for k in r}), "steady": fields,
        "covered": None if done is None else sorted(done),
    }


def a_known(a: list[dict], i: int, spec: dict) -> bool:
    """Run 1 had a ticket for it, so a second one is a duplicate."""
    return to_finding(a[i], spec)[0] is not None
