"""Puts a set of changes together, finds what they break, offers fixes and picks the release that fits the hours."""

import csv
import difflib
import io
import re
import time
from collections import Counter
from itertools import combinations

from .artefacts import build, read
from .formula import show
from .simulate import Run, typed

HOURS = {"merge": 1.0, "value": 0.5, "column": 0.5}


def rows(text: str) -> list[dict[str, str]]:
    return [
        {(k or "").strip(): (v or "").strip() if isinstance(v, str) else "" for k, v in r.items()}
        for r in csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
    ]


def merge(base: str, ours: str, theirs: str) -> str | None:
    """A three-way merge by lines, or None when both sides changed the same place."""
    b, edits = base.splitlines(), []
    for side in (ours.splitlines(), theirs.splitlines()):
        edits.append(
            [
                (i1, i2, side[j1:j2])
                for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, b, side, autojunk=False).get_opcodes()
                if tag != "equal"
            ]
        )
    for i1, i2, new in edits[0]:
        for k1, k2, other in edits[1]:
            if (i1, i2, new) != (k1, k2, other) and i1 <= k2 and k1 <= i2:
                return None
    out, at = [], 0
    for i1, i2, new in sorted({(i1, i2, tuple(new)) for side in edits for i1, i2, new in side}):
        out += b[at:i1] + list(new)
        at = i2
    return "\n".join(out + b[at:]) + "\n"


def _swap(text: str, old: str, new: str) -> str:
    for a, z in (("'", "'"), ('"', '"'), ("<stringValue>", "</stringValue>"), ("&quot;", "&quot;")):
        text = text.replace(a + old + z, a + new + z)
    return text


def _drop_column(text: str, field: str) -> str | None:
    """Takes a source column out of a Power BI table, unless a measure uses it."""
    names = [
        m[1] or m[2]
        for m in re.finditer(
            r"\tcolumn\s+(?:'([^']+)'|(\S+))\n(?:\t\t[^\n]*\n)*?\t\tsourceColumn: " + re.escape(field) + r"\b", text
        )
    ]
    measures = " ".join(re.findall(r"^\tmeasure[^\n]*", text, re.M))
    if any(f"[{n}]" in measures for n in names):
        return None
    text = re.sub(
        r"\tcolumn[^\n]*\n(?:\t\t[^\n]*\n)*?\t\tsourceColumn: " + re.escape(field) + r"\n(?:\t\t[^\n]*\n)*\n?", "", text
    )
    return re.sub(r',\s*"' + re.escape(field) + r'"|"' + re.escape(field) + r'"\s*,\s*', "", text)


def _line(text: str, needle: str) -> tuple[int, str]:
    for n, line in enumerate(text.splitlines(), 1):
        if needle in line:
            return n, line.strip()
    return 0, ""


def _measures(org, records) -> dict[tuple[str, str], float]:
    out = {}
    for p in org.of("report"):
        for m in p.body["measures"]:
            hit = [r for r in records if show(r.get(m["by"])) in m["values"]]
            out[p.path, m["name"]] = sum(r.get(m["sum"]) or 0 for r in hit) if m["sum"] else len(hit)
    return out


class Workbench:
    """One workspace. Results are kept for the length of one request, because attribution asks for many of the same sets."""

    def __init__(self, ws: dict):
        self.ws = ws
        self.changes = {c["id"]: c for c in ws["changes"]}
        self.records = [r for r in rows(ws["records"]) if r.get("Id")]
        self.events = {e["Id"]: e for e in rows(ws["events"]) if e.get("Id")}
        self.kept: dict = {}
        self.money = next((n for n, f in build(ws["org"]).fields.items() if f["type"] == "Currency"), None)
        self.base = self._run(ws["org"], [])
        self.week = self._week_problems()
        self.base_static = {(i["kind"], i["file"], i["key"]) for i in self._static(self.base["org"], ws["org"], [])}

    def _week_problems(self) -> list[dict]:
        """What in the two CSV files could not be run. A week that did not happen must not end in an all-clear."""
        out, runs = [], self.base["runs"]
        all_records, all_events = rows(self.ws["records"]), rows(self.ws["events"])
        some = lambda ids: ", ".join(ids[:3]) + (f" and {len(ids) - 3} more" if len(ids) > 3 else "")  # noqa: E731
        twice = lambda found: [i for i, n in Counter(r["Id"] for r in found if r.get("Id")).items() if n > 1]  # noqa: E731
        for file, found in (("renewals.csv", all_records), ("events.csv", all_events)):
            if no_id := sum(not r.get("Id") for r in found):
                out.append({"file": file, "why": f"{no_id} {'line' if no_id == 1 else 'lines'} without an Id"})
            if ids := twice(found):
                out.append({"file": file, "why": f"{some(ids)} is there more than once, and only the last line is used"})
        if not runs:
            out.append({"file": "renewals.csv", "why": "it has no record to run"})
        elif not self.events.keys() & runs.keys():
            out.append({"file": "events.csv", "why": "it has no event for a record in renewals.csv, so no flow was run"})
        elif ids := [i for i in self.events if i not in runs]:
            out.append({"file": "events.csv", "why": f"{some(ids)} is not in renewals.csv"})
        known = {p.path.rsplit("/", 1)[-1].split(".")[0] for p in self.base["org"].of("cloud flow") if p.body["on"] == "request"}
        used = {e.get("By", "user") for i, e in self.events.items() if i in runs}
        if odd := sorted(used - known - {"user"}):
            out.append({"file": "events.csv", "why": f"there is no flow {some(odd)} that can start an event"})
        if bad := [i for i, r in runs.items() if r.errors or not r.settled]:
            out.append({"file": "events.csv", "why": f"the events of {some(bad)} already fail today, so there is nothing to compare"})
        return out

    def _run(self, files: dict[str, str], replaces: list[dict]) -> dict:
        org = build(self._readable(files))
        org.problems = build(files).problems
        as_new = {(r["field"], r["from"]): r["to"] for r in replaces}
        records = [{k: as_new.get((k, v), v) for k, v in r.items()} for r in self.records]
        data = [typed(org, r) for r in records]
        runs = {}
        for r in data:
            run = Run(org, r)
            if e := self.events.get(r["Id"]):
                run.event(
                    e.get("By", "user"),
                    e.get("Field", ""),
                    as_new.get((e.get("Field", ""), e.get("Value", "")), e.get("Value", "")),
                )
            runs[r["Id"]] = run
        return {"org": org, "runs": runs, "records": records, "measures": _measures(org, data), "as_new": as_new}

    def _readable(self, files: dict[str, str]) -> dict[str, str]:
        """Runs an unreadable file in its production version, so that one typing slip does not look like a deleted field."""
        old = self.ws["org"]
        return {p: old[p] if p in old and read(p, t)[1] and not read(p, old[p])[1] else t for p, t in files.items()}

    def assemble(self, included: list[str], fixes: set[str]) -> dict:
        files, by_file = dict(self.ws["org"]), {}
        picked = [c for c in self.ws["changes"] if c["id"] in included]
        clashes, applied = [], []
        for c in picked:
            for path, text in c["files"].items():
                by_file.setdefault(path, []).append(c["id"])
                files[path] = text
            for path in c["deletes"]:
                by_file.setdefault(path, []).append(c["id"])
                files.pop(path, None)
        for path, ids in by_file.items():
            if len(ids) < 2:
                continue
            versions = [self.changes[i]["files"].get(path) for i in ids]
            merged, base = versions[0], self.ws["org"].get(path)
            for v in versions[1:]:
                merged = merge(base, merged, v) if None not in (merged, v, base) else None
            # Merged text that no longer reads as a file of its kind is no fix.
            if merged is not None and read(path, merged)[1]:
                merged = None
            if len(set(versions)) == 1:
                continue
            fix = (
                self._fix(
                    "merge",
                    path,
                    "",
                    files.get(path, ""),
                    merged,
                    self.changes[ids[-1]]["owner"],
                    f"Combine {' and '.join(ids)} into one file",
                )
                if merged
                else None
            )
            if fix and fix["id"] in fixes:
                files[path] = merged
                applied.append(fix)
            else:
                clashes.append((path, ids, fix))
        replaces = [r for c in picked for r in c["replaces"]]
        org = build(files)
        for part in org.parts:
            for ref in part.refs:
                fix = self._repair(part.path, ref, org, files, picked)
                if fix and fix["id"] in fixes and fix["id"] not in {a["id"] for a in applied}:
                    files[part.path] = fix["after"]
                    applied.append(fix)
        return {"files": files, "clashes": clashes, "applied": applied, "replaces": replaces, "picked": picked}

    @staticmethod
    def _fix(kind, path, key, before, after, owner, title) -> dict:
        diff = list(difflib.unified_diff(before.splitlines(), after.splitlines(), lineterm="", n=2))[2:]
        return {
            "id": f"{kind}:{path}:{key}",
            "title": title,
            "file": path,
            "owner": owner,
            "hours": HOURS[kind],
            "after": after,
            "diff": diff,
        }

    def _repair(self, path, ref, org, files, picked) -> dict | None:
        field = org.fields.get(ref.field)
        if field is None and ref.field.endswith("__c"):
            owner = next(
                (c["owner"] for c in picked if any(d.endswith(f"/{ref.field}.field-meta.xml") for d in c["deletes"])), None
            )
            after = _drop_column(files[path], ref.field) if owner and path.endswith(".tmdl") else None
            return (
                self._fix("column", path, ref.field, files[path], after, owner, f"Take {ref.field} out of the report")
                if after and after != files[path]
                else None
            )
        if field and field["values"] is not None and ref.literal and ref.literal not in field["values"]:
            for c in picked:
                for r in c["replaces"]:
                    if (r["field"], r["from"]) == (ref.field, ref.literal):
                        after = _swap(files[path], r["from"], r["to"])
                        title = f'Change "{r["from"]}" to "{r["to"]}"'
                        return (
                            self._fix("value", path, ref.literal, files[path], after, c["owner"], title)
                            if after != files[path]
                            else None
                        )
        return None

    def _static(self, org, files, picked) -> list[dict]:
        out, seen = [], set()
        for p in org.parts:
            for ref in p.refs:
                f = org.fields.get(ref.field)
                gone = f is None and ref.field.endswith("__c")
                stale = f and f["values"] is not None and ref.literal and ref.literal not in f["values"]
                kind = "missing field" if gone else ("bad write" if ref.how == "writes" else "silent value") if stale else ""
                key = ref.field if gone else ref.literal
                if not kind or (kind, p.path, key) in seen:
                    continue
                seen.add((kind, p.path, key))
                n, text = _line(files[p.path], key)
                out.append({"kind": kind, "file": p.path, "key": key, "name": p.name, "part": p.kind, "field": ref.field, "loud": kind != "silent value",
                            "line": n, "line_text": text, "fix": self._repair(p.path, ref, org, files, picked)})  # fmt: skip
        return out

    def evaluate(self, included, fixes) -> dict:
        key = (tuple(c for c in self.changes if c in included), frozenset(fixes))
        if key not in self.kept:
            self.kept[key] = self._evaluate(*key)
        return self.kept[key]

    def _premium(self, ids) -> float:
        return sum(self.base["runs"][i].rec.get(self.money) or 0 for i in ids) if self.money else 0

    def _issue(self, kind, file, loud, title, detail, records=(), **more) -> dict:
        return {"id": f"{kind}:{file}:{more.get('key', '')}", "kind": kind, "file": file, "loud": loud, "title": title, "detail": detail, "records": list(records),
                "premium": self._premium(records), "line": 0, "line_text": "", "fix": None, "key": "", **more}  # fmt: skip

    def _evaluate(self, included, fixes) -> dict:
        put = self.assemble(included, fixes)
        now = self._run(put["files"], put["replaces"])
        base, org, issues = self.base, now["org"], []
        changed = {p for c in put["picked"] for p in c["files"]}
        names = {p.path: p.name for p in [*base["org"].parts, *org.parts]}
        for path, ids, fix in put["clashes"]:
            last, lost = ids[-1], ids[:-1]
            issues.append(self._issue("overwritten", path, False, f"{last} overwrites {' and '.join(lost)}",
                f"Both changed {names.get(path, path)}, each from the version in production. Salesforce replaces the whole file, so the last one wins and the work of {' and '.join(lost)} is gone.",
                fix=fix, changes=ids))  # fmt: skip

        runs = [(i, base["runs"][i], now["runs"][i]) for i in base["runs"]]
        loops, refused, stopped = {}, {}, set()
        for i, a, b in runs:
            if a.settled and not b.settled:
                loops.setdefault(b.touched_by[-1] if b.touched_by else "", []).append(i)
            for source, message in b.errors:
                if (source, message) not in a.errors and source != "user" and a.settled and b.settled:
                    refused.setdefault((source, message), []).append(i)
                    stopped.add(i)
        for path, ids in loops.items():
            one = now["runs"][ids[0]]
            issues.append(self._issue("loop", path, False, f"{names.get(path, path)} and Salesforce never agree",
                f"One automation sets a value, another sets it back, and each save starts them again. After {len(one.steps)} steps on the first renewal it was still going.", ids))  # fmt: skip
        for (path, message), ids in refused.items():
            tasks = sum(len(base["runs"][i].tasks) - len(now["runs"][i].tasks) for i in ids)
            issues.append(self._issue("refused", path, True, f"Salesforce refuses what {names.get(path, path)} writes",
                f"The save fails with: {message}" + (f" The {tasks} tasks that follow are not created." if tasks > 0 else ""), ids, key=message))  # fmt: skip

        lost = {}
        for i, a, b in runs:
            if i in stopped:
                continue
            for path in {p for p, _ in a.emails + a.tasks}:
                if path not in changed and sum(p == path for p, _ in b.emails + b.tasks) < sum(
                    p == path for p, _ in a.emails + a.tasks
                ):
                    lost.setdefault(path, []).append(i)
        for s in self._static(org, put["files"], put["picked"]):
            if (s["kind"], s["file"], s["key"]) in self.base_static:
                continue
            ids = lost.pop(s["file"], []) if s["kind"] == "silent value" else []
            label = org.fields.get(s["field"], {}).get("label", s["field"])
            if s["kind"] == "missing field":
                title = f"{s['name']} report: the refresh fails" if s["part"] == "report" else f"{s['name']}: the flow fails"
                detail = f"It asks for {s['field']}, which this release removes." + (
                    " Salesforce does not know that a Power BI file uses the field, so it lets you delete it."
                    if s["part"] == "report"
                    else ""
                )
            elif s["kind"] == "bad write":
                title, detail = (
                    f"{s['name']} writes a value that is gone",
                    f"It sets {label} to {s['key']}, which is no longer on the list.",
                )
            else:
                still = sum(r.get(s["field"]) == s["key"] for r in now["records"])
                detail = f"It looks for {label} {s['key']}. " + (
                    f"{still} {'record' if still == 1 else 'records'} still hold it, but nobody can choose it any more."
                    if still
                    else "No record has that value after this release, so the condition is just never true."
                )
                moved = [
                    (m, v, now["measures"].get(k))
                    for k, v in base["measures"].items()
                    for m in [k[1]]
                    if k[0] == s["file"] and now["measures"].get(k) != v
                ]
                title = f"{s['name']} stops, and nothing reports it"
                if s["part"] == "report":
                    title = f"{s['name']} report " + ("shows a wrong number" if moved else "looks for a value that is gone")
                elif not ids:
                    title = f"{s['name']} looks for a value that is gone"
                if s["part"] == "report":
                    detail += "".join(
                        f" {m} goes from {a:,.0f} to {b:,.0f}, with the same renewals." for m, a, b in moved if b is not None
                    )
                elif ids:
                    detail += f" {len(ids)} renewals next week get nothing from it."
            if s["kind"] == "bad write" and any(i["kind"] == "refused" and i["file"] == s["file"] for i in issues):
                continue
            issues.append(
                self._issue(
                    s["kind"],
                    s["file"],
                    s["loud"],
                    title,
                    detail,
                    ids,
                    key=s["key"],
                    line=s["line"],
                    line_text=s["line_text"],
                    fix=s["fix"],
                )
            )
        for path, ids in lost.items():
            issues.append(
                self._issue(
                    "lost",
                    path,
                    False,
                    f"{names.get(path, path)} does less than before",
                    f"{len(ids)} renewals next week no longer get what it sends or creates.",
                    ids,
                )
            )

        troubled = {i for x in issues for i in x["records"]}
        moves: dict[str, list[str]] = {}
        for i, a, b in runs:
            if i in troubled:
                continue
            for k in b.rec:
                old, new = show(a.rec.get(k)), show(b.rec.get(k))
                if new != now["as_new"].get((k, old), old):
                    moves.setdefault(
                        f"{org.fields.get(k, {}).get('label', k)}: {old or 'blank'} becomes {new or 'blank'}", []
                    ).append(i)
            for x, y, more, less in (
                (a.emails, b.emails, "sends an email it did not send before", "no longer sends an email it sent before"),
                (a.tasks, b.tasks, "creates a task it did not create before", "no longer creates a task it created before"),
            ):
                was, will = Counter(p for p, _ in x), Counter(p for p, _ in y)
                for p in was | will:
                    if was[p] != will[p]:
                        moves.setdefault(f"{names[p]}: {more if will[p] > was[p] else less}", []).append(i)
            if any(s == "user" for s, _ in b.errors) and not a.errors:
                moves.setdefault("A user is asked to correct the record before saving", []).append(i)
        return {**put, "now": now, "issues": issues, "moves": moves, "problems": [*org.problems, *self.week]}

    def hours(self, put: dict) -> dict[str, float]:
        used = dict.fromkeys(self.ws["admins"], 0.0)
        for c in put["picked"]:
            used[c["owner"]] = used.get(c["owner"], 0) + c["hours"]
        for f in put["applied"]:
            used[f["owner"]] = used.get(f["owner"], 0) + f["hours"]
        return used

    def repaired(self, included) -> tuple[dict, set[str]]:
        """The release with every fix that code can make."""
        fixes: set[str] = set()
        for _ in range(6):
            r = self.evaluate(included, fixes)
            more = {i["fix"]["id"] for i in r["issues"] if i["fix"]} - fixes
            if not more:
                break
            fixes |= more
        return r, fixes


def analyse(ws: dict, included: list[str], fixes: set[str]) -> dict:
    b = Workbench(ws)
    included = [c for c in b.changes if c in included]
    r = b.evaluate(included, fixes)
    issues = []
    for i in r["issues"]:
        same = lambda x, i=i: (x["kind"], x["file"], x["key"]) == (i["kind"], i["file"], i["key"])  # noqa: E731
        by = i.get("changes") or [
            c for c in included if not any(map(same, b.evaluate([x for x in included if x != c], fixes)["issues"]))
        ]
        cure = []
        if i["kind"] == "loop":
            cure = [c for c in b.changes if c not in included and not any(map(same, b.evaluate([*included, c], fixes)["issues"]))]
        # Some problems are only a result of another one: then the fix of that one is the way out.
        fix = i["fix"] or next(
            (
                x["fix"]
                for x in r["issues"]
                if x["fix"] and not cure and not any(map(same, b.evaluate(included, fixes | {x["fix"]["id"]})["issues"]))
            ),
            None,
        )
        issues.append({**i, "fix": fix, "changes": by or included, "goes_away_with": cure})
    issues.sort(key=lambda i: (i["loud"], -i["premium"]))
    used = b.hours(r)
    hours = {n: {"used": used[n], "has": ws["admins"].get(n, 0)} for n in used}
    runs, base = r["now"]["runs"], b.base["runs"]
    shown = {i for x in issues for i in x["records"]}
    clip = lambda steps: steps if len(steps) <= 14 else [*steps[:12], f"and {len(steps) - 13} more steps", steps[-1]]  # noqa: E731
    name = {x["Id"]: x.get("Name") or x["Id"] for x in b.records}
    return {
        "included": included, "issues": issues, "not_checked": r["problems"], "fixes": r["applied"], "hours": hours,
        "over": [n for n, h in hours.items() if h["used"] > h["has"]],
        "verdict": "stop" if issues else "unsure" if r["problems"] else "go",
        "confirm": [{"text": t, "records": len(ids)} for t, ids in r["moves"].items()],
        "traces": {i: {"name": name[i], "premium": b._premium([i]), "before": clip(base[i].steps), "after": clip(runs[i].steps)} for i in shown},
        "today": {"emails": sum(len(x.emails) for x in base.values()), "tasks": sum(len(x.tasks) for x in base.values())},
        "after": {"emails": sum(len(x.emails) for x in runs.values()), "tasks": sum(len(x.tasks) for x in runs.values())},
        "saves": sum(c["saves"] for c in r["picked"]), "records": len(b.events.keys() & base.keys()),
        "money": b.base["org"].fields[b.money]["label"].lower() if b.money else "",
    }  # fmt: skip


def best(ws: dict, seconds: float = 8) -> dict:
    """The set that saves the most hours a week, with nothing broken and nobody over their hours."""
    b, until = Workbench(ws), time.monotonic() + seconds
    ids = list(b.changes)
    sets = [list(s) for n in range(len(ids) + 1) for s in combinations(ids, n)]
    worth = lambda s: sum(b.changes[c]["saves"] for c in s)  # noqa: E731
    cost = lambda s: sum(b.changes[c]["hours"] for c in s)  # noqa: E731
    for s in sorted(sets, key=lambda s: (-worth(s), cost(s), s)):
        plain = b.hours({"picked": [b.changes[c] for c in s], "applied": []})
        if any(h > ws["admins"].get(n, 0) for n, h in plain.items()):
            continue
        if time.monotonic() > until:
            return {"included": [], "fixes": [], "saves": 0, "complete": False, "left_out": []}
        r, fixes = b.repaired(s)
        if r["issues"] or (r["problems"] and s) or any(h > ws["admins"].get(n, 0) for n, h in b.hours(r).items()):
            continue
        left = [{"id": c, "why": _why_not(b, s, c)} for c in ids if c not in s]
        return {
            "included": s,
            "fixes": sorted(f["id"] for f in r["applied"]),
            "saves": worth(s),
            "complete": True,
            "left_out": left,
        }
    return {"included": [], "fixes": [], "saves": 0, "complete": True, "left_out": []}


def _why_not(b: Workbench, chosen: list[str], extra: str) -> str:
    r, _ = b.repaired([c for c in b.changes if c in {*chosen, extra}])
    if r["issues"]:
        return f"Still open after the automatic fixes: {r['issues'][0]['title']}."
    if r["problems"]:
        return f"Cannot be checked: {r['problems'][0]['why']}."
    over = [(n, h) for n, h in b.hours(r).items() if h > b.ws["admins"].get(n, 0)]
    if over:
        return f"{over[0][0]} would need {over[0][1]:g} hours and has {b.ws['admins'].get(over[0][0], 0):g}."
    if not b.changes[extra]["saves"]:
        return "It would add no saved hours."
    return "Another set saves more hours a week."
