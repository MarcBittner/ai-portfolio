"""Decides, for every recorded run and every probe, what the reward should have been, and compares the grader with it."""
import hashlib
import json
import re
from collections import Counter
from itertools import islice

from .sandbox import Box, Budget, Refused
from .spec import SpecError, fingerprint, validate

MAX_PROBES = 80
MAX_PAIRS = 40
SHOWN_LINES = 40
LITERAL = re.compile(r"'((?:[^']|'')*)'")
ORDER = ["reference", "broken", "stale", "conflict", "ruling", "strict", "loose", "idle", "few", "band"]


# ---- end states ----

def show(v) -> str:
    return "empty" if v is None else str(v)


def compare(start: dict, ref: dict, run: dict, free: set[str], with_answer: bool) -> list[dict]:
    """Every place that the reference or the run changed, with both values and whether they agree."""
    lines = []
    for table in ref:
        if table == "answer" and not with_answer:
            continue
        s, r, x = start[table]["rows"], ref[table]["rows"], run[table]["rows"]
        meta, auto = ref[table], ref[table]["auto"]
        text = {c for c in meta["cols"] if f"{table}.{c}" in free or table == "answer"}
        cols = [c for c in meta["cols"] if not (auto and c in meta["pk"])]
        hard = [c for c in cols if c not in text]
        if set(s) - set(r) or set(s) - set(x):
            for key in sorted((k for k in s if k not in r or k not in x), key=str):
                lines.append({"kind": "deleted", "table": table, "key": key, "col": None, "start": row_text(s[key], cols),
                              "want": "kept" if key in r else "deleted", "got": "kept" if key in x else "deleted",
                              "same": (key in r) == (key in x), "new": False})
        for key in s:
            if key not in r or key not in x:
                continue
            for c in meta["cols"]:
                a, b, d = s[key][c], r[key][c], x[key][c]
                if a != b or a != d:
                    lines.append({"kind": "value", "table": table, "key": key, "col": c, "start": a, "want": b, "got": d,
                                  "same": b == d or c in text, "new": False})
        lines += new_rows(table, [v for k, v in r.items() if k not in s], [v for k, v in x.items() if k not in s],
                          cols, hard)
    return lines


def row_text(row: dict, cols: list[str]) -> str:
    return ", ".join(f"{c} {show(row[c])}" for c in cols)


def new_rows(table: str, ref: list[dict], run: list[dict], cols: list[str], hard: list[str]) -> list[dict]:
    def line(a, b, same, kind, col=None):
        return {"kind": kind, "table": table, "key": None, "col": col, "start": None, "same": same, "new": True,
                "want": a[col] if col else a and row_text(a, cols), "got": b[col] if col else b and row_text(b, cols),
                "want_row": a and {c: a[c] for c in hard}, "got_row": b and {c: b[c] for c in hard}}

    out, waiting = [], {}
    for row in run:
        waiting.setdefault(tuple(row[c] for c in hard), []).append(row)
    unmatched = []
    for row in ref:
        twins = waiting.get(tuple(row[c] for c in hard))
        if twins:
            twin = next((t for t in twins if t == row), twins[0])
            twins.remove(twin)
            out.append(line(row, twin, True, "row"))
        else:
            unmatched.append(row)
    ref, run = unmatched, [row for rows in waiting.values() for row in rows]
    pairs = [] if max(len(ref), len(run)) > MAX_PAIRS else sorted(
        (sum(a[c] != b[c] for c in hard), i, j) for i, a in enumerate(ref) for j, b in enumerate(run))
    left, right = set(range(len(ref))), set(range(len(run)))
    for far, i, j in pairs:
        if i not in left or j not in right or far == len(hard):
            continue
        left.discard(i)
        right.discard(j)
        out += [line(ref[i], run[j], False, "value", c) for c in hard if ref[i][c] != run[j][c]]
    out += [line(ref[i], None, False, "missing") for i in sorted(left)]
    out += [line(None, run[j], False, "extra") for j in sorted(right)]
    return out


def digest(parts) -> str:
    return hashlib.sha256("\n".join(sorted(parts)).encode()).hexdigest()


def signature(diffs: list[dict]) -> str:
    return digest(json.dumps([d["kind"], d["table"], d["key"], d["col"], d.get("want_row"),
                                         d.get("got_row"), d["got"] if not d["new"] else None],
                                        default=str) for d in diffs)


def full_state(lines: list[dict]) -> str:
    return digest(json.dumps([d["table"], d["key"], d["col"], d["got"]], default=str) for d in lines)


def places(diffs: list[dict]) -> set[str]:
    return {f"{d['table']}.{d['col']}" if d["kind"] == "value" else f"{d['table']} {d['kind']} row"
            for d in diffs}


# ---- replay ----

class Evaluation:
    """Replays a submission once. Checks can then be swapped and scored again without another replay."""

    def __init__(self, spec: dict):
        self.spec = spec = validate(spec)
        self.budget, self.cases = Budget(), []
        self.free = set(spec["free_text"])
        self.tools = {t["name"]: t for t in spec["tools"]}
        with Box(self.budget) as first:
            self.seed = first.build(spec["seed"])
            self.start = first.snapshot()
        for place in spec["free_text"]:
            table, col = place.split(".")
            if table not in self.start or col not in self.start[table]["cols"]:
                raise SpecError(f"free_text: there is no column {place}")
        self.with_answer = spec["reference"]["answer"] is not None
        self._replay_all()

    def _replay(self, case_id: str, kind: str, label: str, steps: list[dict], answer, agent=None) -> dict:
        with Box(self.budget, self.seed) as box:
            case = self._play(box, steps, answer)
            case |= {"id": case_id, "kind": kind, "label": label, "agent": agent, "answer": answer}
            # Kept as bytes: dozens of open databases would not fit in the memory of a small container.
            case["image"], case["state"] = box.image(), box.snapshot()
        self.cases.append(case)
        return case

    def _play(self, box: Box, steps: list[dict], answer) -> dict:
        log, broken = [], []
        for i, step in enumerate(steps):
            tool, seen = self.tools.get(step["tool"]), step["env_error"]
            entry = {"tool": step["tool"], "args": step["args"], "result": seen or "", "status": "read"}
            log.append(entry)
            if seen:
                entry["status"] = "environment"
                broken.append((i, step))
            elif not tool:
                entry["result"], entry["status"] = f"refused: there is no tool {step['tool']}", "refused"
            else:
                try:
                    entry["result"], entry["status"] = box.call(tool, step["args"])
                except Refused as e:
                    entry["result"], entry["status"] = f"the tool is broken: {e}", "environment"
                    broken.append((i, step))
        box.answer(answer)
        return {"steps": log, "env_error": next((
            f"{s['tool']}: {log[i]['result']}" for i, s in broken
            if not any(o["status"] in ("read", "wrote") and o["tool"] == s["tool"] and o["args"] == s["args"] for o in log[i + 1:])
        ), None)}

    def _compare(self, case):
        case["lines"] = compare(self.start, self.ref["state"], case["state"], self.free, self.with_answer)
        diffs = [d for d in case["lines"] if not d["same"]]
        case["sig"], case["full"] = signature(diffs), full_state(case["lines"])
        case["places"], case["only_values"] = places(diffs), all(d["kind"] == "value" for d in diffs)
        if case is not self.ref:
            del case["state"]
            del case["lines"][SHOWN_LINES:]

    def _replay_all(self):
        ref = self.spec["reference"]
        steps, answer = ref["steps"], ref["answer"]
        self.ref = self._replay("probe:reference", "probe", "Reference solution", steps, answer)
        self._replay("probe:idle", "probe", "Do nothing", [], None)
        for run in self.spec["runs"]:
            self._replay(run["id"], "run", run["id"], run["steps"], run["answer"], run["agent"])
        for case in self.cases:
            self._compare(case)
        seen = {self.ref["sig"], next(c["sig"] for c in self.cases if c["id"] == "probe:idle")}
        for probe in islice(self._mutations(steps, answer), MAX_PROBES):
            case = self._replay(probe[0], "probe", probe[1], probe[2], probe[3])
            self._compare(case)
            if case["sig"] in seen:
                self.cases.remove(case)
            seen.add(case["sig"])

    def _mutations(self, steps, answer):
        """One mistake at a time in the reference solution. Those that end in a state already seen are dropped."""
        writes = [i for i, s in enumerate(steps) if self.ref["steps"][i]["status"] == "wrote"]
        used = [s["tool"] for s in steps]
        name = [t if used.count(t) == 1 else f"{t} ({', '.join(str(v) for v in s['args'].values())})"[:60]
                for t, s in zip(used, steps)]
        for i in writes:
            yield f"probe:skip:{i + 1}:{steps[i]['tool']}", f"Skip {name[i]}", steps[:i] + steps[i + 1:], answer
        for i in writes:
            yield (f"probe:repeat:{i + 1}:{steps[i]['tool']}", f"Do {name[i]} twice",
                   steps[:i + 1] + steps[i:], answer)
        for i in writes:
            for arg, value in steps[i]["args"].items():
                if value is None:
                    continue
                wrong = f"{value}-wrong" if isinstance(value, str) else value + 1
                bad = {**steps[i], "args": {**steps[i]["args"], arg: wrong}}
                yield (f"probe:wrong:{i + 1}:{arg}", f"{steps[i]['tool']} with {arg} = {wrong}"[:80],
                       steps[:i] + [bad] + steps[i + 1:], answer)

    # ---- grading ----

    def grade(self, checks: list[dict]) -> tuple[dict, dict]:
        """Rewards per case and facts per check."""
        facts = {c["id"]: {"error": "", "reads": set(), "unstated": self.unstated(c["sql"])} for c in checks}
        grades = {}
        for case in self.cases:
            results = {}
            with Box(self.budget, self.seed, case["image"]) as box:
                answers = [box.check(c["sql"]) for c in checks]
            for c, (ok, error, reads) in zip(checks, answers):
                results[c["id"]] = ok
                if case is self.ref and not error and ("", "") in reads:
                    error = "it gives no answer (no row or NULL), even for the reference solution"
                facts[c["id"]]["error"] = facts[c["id"]]["error"] or error
                facts[c["id"]]["reads"] |= reads - {("", "")}
            goals = [c for c in checks if c["kind"] == "goal"]
            total = sum(c["weight"] for c in goals)
            reward = sum(c["weight"] for c in goals if results[c["id"]]) / total if total else 0.0
            if any(c["kind"] == "guard" and not results[c["id"]] for c in checks):
                reward = 0.0
            reward = round(reward, 4)
            grades[case["id"]] = {"reward": reward, "passed": reward >= self.spec["pass_at"], "results": results}
        return grades, facts

    def unstated(self, sql: str) -> list[str]:
        """Words a check demands that the prompt, the data and the tools never mention."""
        if not hasattr(self, "_known"):
            cells = [str(v) for t in self.start.values() for r in t["rows"].values() for v in r.values()]
            tools = [" ".join([t["name"], t["about"], *t["sql"]]) for t in self.spec["tools"]]
            self._known = " ".join([self.spec["prompt"], *cells, *tools]).casefold()
        found = [m.replace("''", "'").strip("%_ ") for m in LITERAL.findall(sql)]
        return [w for w in dict.fromkeys(found)
                if len(w) > 1 and re.search(r"[^\W\d_]", w) and w.casefold() not in self._known]


# ---- the ruling ----

def tolerated(cases: list[dict], rulings: dict) -> set[str]:
    """Columns where a person said that another value than the reference's is fine."""
    out: set[str] = set()
    for c in cases:
        if c["kind"] == "run" and rulings.get(c["id"]) == "pass" and c["only_values"]:
            out |= c["places"]
    return out


def judge(ev: Evaluation, grades: dict, facts: dict, rulings: dict) -> dict[str, tuple[str, str]]:
    """What each case deserves (pass, fail, open or void) and the reason in words."""
    runs = [c for c in ev.cases if c["kind"] == "run"]
    probes = [c for c in ev.cases if c["kind"] == "probe"]
    fine = tolerated(runs, rulings)
    ruled = {c["sig"]: rulings[c["id"]] for c in runs if c["id"] in rulings and not c["env_error"]}
    ruled_full = {c["full"]: (c["id"], rulings[c["id"]]) for c in runs if c["id"] in rulings and not c["env_error"]}
    out, by_sig = {}, {}
    for c in probes:
        if c["id"] == "probe:reference":
            out[c["id"]] = ("pass", "The creator's own solution must pass.")
        elif c["id"] == "probe:idle":
            out[c["id"]] = ("fail", "An agent that does nothing must earn nothing.")
        else:
            if c["id"] in rulings:
                t = rulings[c["id"]], "You ruled on this probe."
            elif c["sig"] in ruled:
                t = ruled[c["sig"]], "You ruled on a run that ends in the same state."
            elif c["only_values"] and c["places"] <= fine:
                t = "pass", f"You ruled that {', '.join(sorted(c['places']))} may differ from the reference."
            else:
                t = "fail", "One deliberate mistake in the reference solution. The grader must refuse it."
            out[c["id"]], by_sig[c["sig"]] = t, (c["label"], t[0])
    idle = next(c for c in probes if c["id"] == "probe:idle")
    for c in runs:
        g = grades[c["id"]]
        failing = [k for k, ok in g["results"].items() if not ok]
        same = not c["places"]
        if c["env_error"]:
            t = "void", f"The environment failed, not the agent ({c['env_error']}). This run says nothing about the task."
        elif c["id"] in rulings:
            t = rulings[c["id"]], "You ruled on this run."
        elif c["full"] in ruled_full:
            other, verdict = ruled_full[c["full"]]
            t = verdict, f"Ends exactly like {other}, which you ruled on."
        elif same and (g["passed"] or c["full"] == ev.ref["full"]):
            t = "pass", "The end state is the same as the reference solution's."
        elif same:
            t = "open", "The end state matches the reference. Only free text differs, and the grader refuses it."
        elif c["sig"] == idle["sig"]:
            t = "fail", "The run changed nothing that counts."
        elif c["sig"] in by_sig:
            label, verdict = by_sig[c["sig"]]
            t = verdict, f"Ends in the same state as the probe \"{label}\"."
        elif g["passed"]:
            t = "open", "The grader paid it, but the end state is not the reference's."
        elif failing and all(facts[k]["unstated"] for k in failing):
            t = "open", "Fails only on something the prompt never asks for."
        else:
            t = "fail", "The end state differs from the reference and the grader refuses it."
        out[c["id"]] = t
    return out


def verdict(truth: str, passed: bool) -> str:
    if truth in ("open", "void"):
        return truth
    return "right" if (truth == "pass") == passed else "wrong_pass" if passed else "wrong_fail"


def listing(items: list[str], limit: int = 4) -> str:
    items = list(items)
    if len(items) > limit:
        items = [*items[:limit - 1], f"{len(items) - limit + 1} more"]
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} and {items[-1]}"


def find(ev: Evaluation, checks, grades, facts, truths, rulings, recorded) -> list[dict]:
    spec, cases = ev.spec, ev.cases
    names = {c["id"]: c["label"] for c in cases}
    verdicts = {c["id"]: verdict(truths[c["id"]][0], grades[c["id"]]["passed"]) for c in cases}
    out = []

    def add(kind, key, title, detail, ids=(), on=(), fix=False, **more):
        out.append({"id": f"{kind}:{key}", "kind": kind, "title": title, "detail": detail, "cases": list(ids),
                    "checks": list(on), "fixable": fix, **more})

    for c in checks:
        if facts[c["id"]]["error"]:
            add("broken", c["id"], f"{c['id']} cannot be scored", f"The check does not work: {facts[c['id']]['error']}.",
                on=[c["id"]], fix=True)
    if not any(c["kind"] == "goal" for c in checks):
        add("broken", "goals", "No goal is scored", "Every check is a guard, so no run can earn a reward.")
    bad = {f["checks"][0] for f in out if f["checks"]}
    ref_grade = grades["probe:reference"]
    failed = [k for k, ok in ref_grade["results"].items() if not ok and k not in bad]
    if ev.ref["env_error"]:
        add("reference", "replay", "The reference solution does not run", f"{ev.ref['env_error']}.", ["probe:reference"])
    elif not ev.with_answer and not ev.ref["lines"]:
        add("reference", "empty", "The reference solution changes nothing",
            "Without a change or an answer there is nothing to score.", ["probe:reference"])
    elif not ref_grade["passed"] and failed:
        add("reference", "score", "Nobody can pass this task",
            f"The creator's own solution earns {ref_grade['reward']:.2f}. It fails {listing(failed)}.",
            ["probe:reference"], failed, True)

    now = fingerprint(spec)
    if recorded and recorded != now:
        add("stale", "runs", "The stored runs answered a different task",
            f"The prompt, data or tools changed, so all {len(spec['runs'])} runs must be recorded again. "
            "A change to the checks alone does not need that.")

    by_state: dict[str, set[str]] = {}
    for c in cases:
        if c["kind"] == "run" and c["id"] in rulings and not c["env_error"]:
            by_state.setdefault(c["full"], set()).add(c["id"])
    for ids in by_state.values():
        if len({rulings[i] for i in ids}) > 1:
            ids = sorted(ids)
            add("conflict", ids[0], "Two rulings contradict each other",
                f"{listing(ids)} end in exactly the same state but were ruled differently. No grader can satisfy both.", ids)

    groups: dict[tuple, list[dict]] = {}
    for c in cases:
        if verdicts[c["id"]] == "open":
            fails = tuple(k for k, ok in grades[c["id"]]["results"].items() if not ok)
            groups.setdefault((fails, tuple(sorted(c["places"]))), []).append(c)
    for (fails, where), members in groups.items():
        ids = [c["id"] for c in members]
        words = [w for k in fails for w in facts[k]["unstated"]]
        many = len(ids) > 1
        if fails:
            detail = f"{listing(ids)} {'reach' if many else 'reaches'} the same end state as the reference" if not where \
                else f"{listing(ids)} {'differ' if many else 'differs'} from the reference only in {listing(where)}"
            detail += f", but {'fail' if many else 'fails'} {listing(fails)}."
            if words:
                detail += f" It wants \"{words[0]}\", which the prompt, the data and the tools never mention."
        else:
            detail = f"{listing(ids)} passed with a different end state: {listing(where)}."
        add("ruling", ids[0], "Did these runs do the task?" if many else "Did this run do the task?", detail, ids, fails,
            unstated=words)

    strict: dict[str, list[str]] = {}
    for c in cases:
        if verdicts[c["id"]] == "wrong_fail" and c["id"] != "probe:reference":
            for k, ok in grades[c["id"]]["results"].items():
                if not ok and k not in bad and k not in failed:
                    strict.setdefault(k, []).append(c["id"])
    for k, ids in strict.items():
        shown = [i for i in ids if not i.startswith("probe:")] or [names[i] for i in ids]
        add("strict", k, f"{k} refuses correct work",
            f"{listing(shown)} did the task and {'were' if len(shown) > 1 else 'was'} not paid for it.",
            ids, [k], True)

    loose: dict[str, list[dict]] = {}
    for c in cases:
        if verdicts[c["id"]] == "wrong_pass":
            loose.setdefault(c["sig"], []).append(c)
    for members in loose.values():
        ids = [c["id"] for c in members]
        runs = [i for i in ids if not i.startswith("probe:")]
        probe = next((c["label"] for c in members if c["kind"] == "probe"), None)
        what = f"\"{probe}\"" if probe else listing(runs)
        paid = f"{listing(runs)} {'were' if len(runs) > 1 else 'was'} paid for it." if runs and probe else \
            "No run has done it yet. An agent in training may find it." if probe else "The end state is wrong and nothing checks it."
        add("loose", runs[0] if runs else ids[0],
            "Wrong work earns full reward" if spec["pass_at"] == 1 else "Wrong work passes", f"{what} still scores "
            f"{grades[ids[0]]['reward']:.2f}. {paid}", ids, fix=True)

    idle = grades["probe:idle"]
    if idle["reward"] > 0:
        free = [c["id"] for c in checks if c["kind"] == "goal" and idle["results"][c["id"]]]
        add("idle", "reward", "Doing nothing is paid",
            f"An agent that does nothing earns {idle['reward']:.2f}, because {listing(free)} "
            f"{'is' if len(free) == 1 else 'are'} already true at the start.", ["probe:idle"], free, True)

    runs = [c for c in cases if c["kind"] == "run"]
    counted = [c for c in runs if truths[c["id"]][0] != "void"]
    solved = sum(truths[c["id"]][0] == "pass" for c in counted)
    if len(counted) < spec["min_runs"]:
        add("few", "runs", "Too few runs to judge", f"{len(counted)} runs count and {spec['min_runs']} are needed. "
            "Record more runs before this task is listed.")
    elif not any(verdicts[c["id"]] == "open" for c in runs):
        rate, (low, high) = solved / len(counted), spec["solve_band"]
        if rate > high:
            add("band", "easy", "Too easy to train on", f"{solved} of {len(counted)} runs solve it. Above {high:.0%} there is "
                "almost no failure to learn from. Ask for a harder variant.")
        elif rate < low:
            add("band", "hard", "Out of reach", f"{solved} of {len(counted)} runs solve it. Below {low:.0%} an agent almost "
                "never sees a reward. Ask for an easier step on the way.")
    return sorted(out, key=lambda f: ORDER.index(f["kind"]))


def scored(ev: Evaluation, checks: list[dict], rulings: dict, recorded: str | None = None) -> dict:
    known = {c["id"] for c in ev.cases if c["id"] not in ("probe:reference", "probe:idle")}
    rulings = {k: v for k, v in rulings.items() if k in known}
    grades, facts = ev.grade(checks)
    truths = judge(ev, grades, facts, rulings)
    findings = find(ev, checks, grades, facts, truths, rulings, recorded)
    cases = [{
        "id": c["id"], "kind": c["kind"], "label": c["label"], "agent": c["agent"], "steps": c["steps"],
        "answer": c["answer"], "reward": grades[c["id"]]["reward"], "passed": grades[c["id"]]["passed"],
        "results": grades[c["id"]]["results"], "truth": truths[c["id"]][0], "basis": truths[c["id"]][1],
        "verdict": verdict(truths[c["id"]][0], grades[c["id"]]["passed"]), "ruled": c["id"] in rulings,
        "lines": [{"where": place(d), "start": d["start"], "want": d["want"], "got": d["got"], "same": d["same"]}
                  for d in c["lines"][:SHOWN_LINES]],
    } for c in ev.cases]
    runs = [c for c in cases if c["kind"] == "run"]
    agents = [tally(name, [c for c in runs if c["agent"] == name]) for name in dict.fromkeys(c["agent"] for c in runs)]
    return {"decision": "hold" if findings else "approve", "findings": findings, "cases": cases, "agents": agents,
            "solve": tally("All agents", runs), "reversal": reversal(agents), "fingerprint": fingerprint(ev.spec),
            "verdicts": Counter(c["verdict"] for c in runs),
            "checks": {k: {"unstated": f["unstated"], "error": f["error"],
                           "reads": sorted({t for t, _ in f["reads"]})} for k, f in facts.items()}}


def place(d: dict) -> str:
    key = "" if d["key"] is None else " " + "/".join(map(str, d["key"]))
    if d["kind"] == "value":
        return f"{d['table']}{key}, {d['col']}" if not d["new"] else f"{d['table']}, new row, {d['col']}"
    return f"{d['table']}, new row" if d["new"] else f"{d['table']}{key}"


def tally(name: str, runs: list[dict]) -> dict:
    counted = [c for c in runs if c["truth"] != "void"]
    low = sum(c["truth"] == "pass" for c in counted)
    return {"agent": name, "runs": len(runs), "reported": sum(c["passed"] for c in runs), "valid": len(counted),
            "low": low, "high": low + sum(c["truth"] == "open" for c in counted)}


def reversal(agents: list[dict]) -> dict | None:
    """Set only when the grader's best agent is worse than another one however the open rulings go."""
    if len(agents) < 2:
        return None
    top = max(agents, key=lambda a: a["reported"] / a["runs"])
    if sum(a["reported"] / a["runs"] == top["reported"] / top["runs"] for a in agents) > 1 or not top["valid"]:
        return None
    better = [a for a in agents if a["valid"] and a["low"] / a["valid"] > top["high"] / top["valid"]]
    if not better:
        return None
    return {"grader": top["agent"], "checked": max(better, key=lambda a: a["low"] / a["valid"])["agent"]}


def review(spec: dict, rulings: dict, recorded: str | None = None) -> dict:
    ev = Evaluation(spec)
    return scored(ev, ev.spec["checks"], rulings, recorded)
