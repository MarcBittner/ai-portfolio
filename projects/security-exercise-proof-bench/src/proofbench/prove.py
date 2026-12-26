"""Decides whether an exercise can go to learners, by running it the way learners will answer it."""
import re
import threading
import time
from contextlib import contextmanager
from itertools import combinations
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from . import sql as q
from .logs import NAME, Log, OutOfTime, Result, read_csv, to_csv

SECONDS = 8.0
WAIT = 25.0
ONE_AT_A_TIME = threading.Lock()


class Busy(Exception):
    pass


@contextmanager
def my_turn():
    """Checks run one after another, so that a visitor's time limit is not used up by the others."""
    if not ONE_AT_A_TIME.acquire(timeout=WAIT):
        raise Busy
    try:
        yield
    finally:
        ONE_AT_A_TIME.release()


Short = Field(default="", max_length=300)


class Case(BaseModel):
    id: str = Field(max_length=40)
    name: str = Field(max_length=120)
    kind: Literal["attack", "harmless", "edge"] = "attack"
    story: str = Short
    csv: str = Field(max_length=40_000)
    expected: list[str] = Field(default=[], max_length=50)
    limit: bool = False


class Checker(BaseModel):
    columns: bool = False
    order: bool = False
    contains: list[str] = Field(default=[], max_length=8)
    runs_on: list[str] = Field(default=[], max_length=12)


class Typed(BaseModel):
    label: str = Field(max_length=200)
    sql: str = Field(max_length=4000)
    source: Literal["pilot", "model", "rule", "you"] = "pilot"


class Exercise(BaseModel):
    id: str = Field(max_length=40)
    title: str = Field(max_length=120)
    technique: str = Short
    table: str = Field(max_length=41)
    task: str = Field(max_length=3000)
    csv: str = Field(max_length=40_000)
    expected: list[str] = Field(default=[], max_length=50)
    solution: str = Field(max_length=4000)
    checker: Checker = Checker()
    taught: list[str] = Field(default=[], max_length=30)
    cases: list[Case] = Field(default=[], max_length=12)
    answers: list[Typed] = Field(default=[], max_length=40)

    @field_validator("table")
    @classmethod
    def plain_name(cls, v: str) -> str:
        if not NAME.match(v):
            raise ValueError("The table name may hold letters, digits and _, and must not start with a digit.")
        return v


# --- what the task tells the learner ---------------------------------------------------------

WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty"]


def spoken(number: str) -> list[str]:
    n = float(number)
    forms = [number]
    if n.is_integer() and 0 <= n < len(WORDS):
        forms.append(WORDS[int(n)])
    for unit, size in (("minute", 60), ("hour", 3600), ("day", 86400)):
        if n >= size and n % size == 0:
            k = int(n // size)
            for form in [str(k), *(WORDS[k:k + 1])]:
                forms.append(f"{form} {unit}")
    return forms


def told(limit: q.Limit, task: str) -> tuple[bool, bool]:
    """(the number is in the task, the task also says whether the number itself counts)"""
    low = " ".join(task.lower().split())
    num = "(?:" + "|".join(rf"(?<![\w.]){re.escape(f)}(?![\w]|\.\d)" if not f[-1].isalpha() else rf"\b{re.escape(f)}s?\b"
                           for f in spoken(limit.number)) + ")"
    has = bool(re.search(num, low))
    before, after = {
        ">=": (r"at least|no fewer than|minimum of|from", r"or more|or above|or higher|or longer|and more|and up"),
        "<=": (r"at most|no more than|up to|within|maximum of", r"or less|or fewer|or below|or lower|or shorter"),
        ">": (r"more than|over|above|longer than|exceeds?", r"(?!)"),
        "<": (r"less than|fewer than|under|below|shorter than", r"(?!)"),
    }[limit.op]
    exact = re.search(rf"(?:{before}) (?:\w+ )?{num}", low) or re.search(rf"{num}(?: [\w-]+)? (?:{after})", low)
    return has, bool(exact)


def limit_sentence(limit: q.Limit) -> str:
    n = int(limit.number) if limit.number.isdigit() else None
    phrase = {">=": f"{limit.number} or more", "<=": f"{limit.number} or less",
              ">": f"more than {limit.number}", "<": f"less than {limit.number}"}[limit.op]
    what = limit.what
    distinct = re.fullmatch(r"(?i)count\s*\(\s*distinct\s+(\w+)\s*\)", what)
    if distinct:
        what = f"different values of {distinct[1]}"
    elif re.fullmatch(r"(?i)count\s*\(.*\)", what):
        what = "row" if n == 1 else "rows"
    else:
        return f"The limit for {what.split('.')[-1]} is {phrase}."
    return f"The limit is {phrase} {what}."


def introduced(feature: str, task: str) -> bool:
    return feature.lower() in task.lower() or q.FEATURES[feature][1] in task


def format_told(ex: Exercise, columns: tuple[str, ...]) -> dict:
    task = ex.task.lower()
    return {
        "columns": all(re.search(rf"\b{re.escape(c.lower())}\b", task) for c in columns),
        "order": bool(re.search(r"\b(sort|sorted|order|ordered|descending|ascending)\b|(highest|lowest|newest|oldest) first", task)),
        "contains": [t for t in ex.checker.contains if t.lower() in task],
    }


# --- right or wrong, and what the checker says -----------------------------------------------

def column_of(result: Result, expected: list[str]) -> set[int]:
    """Columns that name each expected value once and nothing else."""
    if result.error:
        return set()
    return {i for i in range(len(result.columns)) if sorted(r[i] for r in result.rows) == sorted(set(expected))}


def passes_text(sql: str, contains: list[str]) -> bool:
    f = q.flat(sql).lower()
    return all(q.flat(t).lower() in f for t in contains)


def same(mine: Result, model: Result, key: int, columns: bool, order: bool) -> bool:
    if mine.error or model.error:
        return False
    if columns:
        if [c.lower() for c in mine.columns] != [c.lower() for c in model.columns]:
            return False
        a, b = list(mine.rows), list(model.rows)
        return a == b if order else sorted(a) == sorted(b)
    want = [r[key] for r in model.rows]
    if not want:
        return not mine.rows
    for i in range(len(mine.columns)):
        got = [r[i] for r in mine.rows]
        if got == want if order else sorted(got) == sorted(want):
            return True
    return False


class Bench:
    def __init__(self, ex: Exercise):
        self.ex, self.deadline = ex, time.monotonic() + SECONDS
        self.head, self.rows = read_csv(ex.csv, "Lesson log")
        self.logs: dict[str, Log] = {}
        self.cases: dict[str, Case] = {}
        lesson = Case(id="lesson", name="Lesson log", csv=ex.csv, expected=ex.expected)
        for case in [lesson, *ex.cases]:
            self.add(case)

    def add(self, case: Case) -> None:
        if case.id in self.cases:
            raise ValueError(f"Two logs share the id {case.id}.")
        head, rows = read_csv(case.csv, case.name)
        if [h.lower() for h in head] != [h.lower() for h in self.head]:
            raise ValueError(f"{case.name}: the columns differ from the lesson log ({', '.join(self.head)}).")
        self.cases[case.id] = case
        self.logs[case.id] = Log(self.ex.table, head, rows, self.deadline)

    def close(self) -> None:
        for log in self.logs.values():
            log.close()

    def key(self, sql: str, ids: list[str]) -> int | None:
        """The one column that is right in all these logs, or None."""
        left: set[int] | None = None
        for i in ids:
            found = column_of(self.logs[i].run(sql), self.cases[i].expected)
            left = found if left is None else left & found
        return min(left) if left else None

    def solved(self, sql: str) -> list[str]:
        """The ids of the logs one column of this answer gets right."""
        best: list[str] = []
        width = len(self.logs["lesson"].run(sql).columns)
        found = {i: column_of(log.run(sql), self.cases[i].expected) for i, log in self.logs.items()}
        for c in range(width):
            hit = [i for i in found if c in found[i]]
            if len(hit) > len(best):
                best = hit
        return best

    def values(self) -> dict[str, list[str]]:
        out = {}
        for i, c in enumerate(self.head):
            v = sorted({r[i] for r in self.rows})
            if 1 < len(v) <= 5 and len(v) < len(self.rows):
                out[c.lower()] = v
        return out


def edge_logs(b: Bench, reference: str, key: int) -> list[Case]:
    """The smallest part of the lesson log the answer still reports, and the same log one line shorter."""
    shown = b.logs["lesson"].run(reference)
    if not shown.rows:
        return []
    target = shown.rows[0][key]

    def reports(rows: list[list[str]]) -> tuple[str, ...]:
        log = Log(b.ex.table, b.head, rows, b.deadline)
        try:
            return tuple(r[key] for r in log.run(reference).rows)
        finally:
            log.close()

    keep, size = list(b.rows), max(1, len(b.rows) // 2)
    while size:
        i = 0
        while i < len(keep):
            shorter = keep[:i] + keep[i + size:]
            if shorter and target in reports(shorter):
                keep = shorter
            else:
                i += size
        size //= 2
    out = [Case(id="edge-in", name="Built: just enough", kind="edge", csv=to_csv(b.head, keep), expected=sorted(set(reports(keep))),
                story=f"The fewest lines of the lesson log for which the answer still reports {target}.")]
    if len(keep) > 1:
        out.append(Case(id="edge-out", name="Built: one line short", kind="edge", csv=to_csv(b.head, keep[:-1]),
                        expected=sorted(set(reports(keep[:-1]))), story="The same log without its last line."))
    return out


def value_logs(b: Bench, reference: str, key: int) -> list[Case]:
    """The lesson log with one column set to one of its few values. Shows what a missing filter does."""
    out = []
    for n, c in enumerate(b.head):
        for v in b.values().get(c.lower(), []):
            rows = [[*r[:n], v, *r[n + 1:]] for r in b.rows]
            log = Log(b.ex.table, b.head, rows, b.deadline)
            res = log.run(reference)
            log.close()
            if not res.error and len(out) < 8:
                out.append(Case(id=f"built-{c}-{len(out)}", name=f"Built: each {c} is {v or 'empty'}", kind="edge",
                                csv=to_csv(b.head, rows), expected=sorted({r[key] for r in res.rows})[:50],
                                story=f"The lesson log with {c} set to {v or 'nothing'} on all lines."))
    return out


def repair(b: Bench) -> str | None:
    """A generated answer that gets more logs right than the model answer and loses none."""
    now = set(b.solved(b.ex.solution))
    shown = b.logs["lesson"].run(b.ex.solution)
    best, gain = None, 0
    for a in q.slips(b.ex.solution, b.head, b.values(), (shown.columns, ())):
        got = set(b.solved(a.sql))
        if got > now and "lesson" in got and len(got) - len(now) > gain:
            best, gain = a.sql, len(got) - len(now)
    return best


def table(result: Result) -> dict:
    return {"columns": result.columns, "rows": result.rows[:12], "more": max(0, len(result.rows) - 12), "error": result.error}


def differs(got: list[str], expected: list[str]) -> str:
    missed = [e for e in expected if e not in got]
    extra = [g for g in dict.fromkeys(got) if g not in expected]
    twice = sorted({g for g in got if got.count(g) > 1})
    few = lambda x: ", ".join(x[:3]) + (f" and {len(x) - 3} more" if len(x) > 3 else "")
    parts = [f"misses {few(missed)}"] * bool(missed) + [f"reports {few(extra)}"] * bool(extra)
    if not parts and twice:
        parts = [f"lists {few(twice)} more than once"]
    return " and ".join(parts)


def explain(b: Bench, sql: str, case_id: str, key: int | None) -> str:
    res = b.logs[case_id].run(sql)
    if res.error:
        return f"stops: {res.error}"
    columns = [key] if key is not None and key < len(res.columns) else range(len(res.columns))
    expected = b.cases[case_id].expected
    best = max(([r[i] for r in res.rows] for i in columns), key=lambda g: len(set(g) & set(expected)), default=[])
    return differs(best, expected) or "gives no single column with the right values"


def prove(ex: Exercise) -> dict:
    with my_turn():
        b = Bench(ex)
        try:
            return _prove(b)
        except OutOfTime:
            raise ValueError(f"The checks took longer than {SECONDS:.0f} seconds. Shorten the logs or the query.") from None
        finally:
            b.close()


def _prove(b: Bench) -> dict:
    ex = b.ex
    lesson = b.logs["lesson"].run(ex.solution)
    unknown = [i for i in ex.checker.runs_on if i not in b.cases]
    if unknown:
        raise ValueError(f"The checker names a log that does not exist: {unknown[0]}.")
    findings: list[dict] = []
    report = {"lesson": table(lesson), "answers": [], "cases": [], "findings": findings}
    if lesson.error or not ex.expected or b.key(ex.solution, ["lesson"]) is None:
        if lesson.error:
            what = f"The database says: {lesson.error}"
        elif not ex.expected:
            what = "Write down who or what the learner should find in the lesson log. Without it nothing can be judged."
        else:
            what = f"On the lesson log it {explain(b, ex.solution, 'lesson', None)}."
        fix = q_repair(b, ex) if ex.expected and not lesson.error else None
        findings.append(finding("answer", "The model answer does not solve its own lesson log", what, [fix] if fix else []))
        return finish(b, report)

    solved = b.solved(ex.solution)
    better = repair(b)
    reference = better or ex.solution
    judged = b.solved(reference)
    key = b.key(reference, judged)
    must = [c for c in ex.cases if not c.limit]
    if better:
        gained = [i for i in judged if i not in solved]
        c = b.cases[gained[0]]
        title = ("The model answer calls harmless activity an attack" if c.kind == "harmless"
                 else "The model answer misses an attack" if c.kind == "attack" else "The model answer fails a log")
        findings.append(finding(
            "answer", title,
            f"On “{c.name}” it {explain(b, ex.solution, c.id, b.key(ex.solution, ['lesson']))}. {c.story} Learners would copy that mistake.",
            [{"label": "Use the answer that passes", "patch": {"solution": better}}],
            evidence=evidence(b, ex.solution, c), before=ex.solution, after=better))
    for c in must:
        if c.id not in judged:
            says = explain(b, reference, c.id, key)
            findings.append(finding(
                "limit", f"Learners are not told what this query cannot do: {c.name.lower()}",
                f"The {'repaired' if better else 'model'} answer {says} there. {c.story} No small change to the query helps, "
                "so the lesson has to say it, or teach another query.",
                [{"label": "Tell the learner", "patch": {
                    "case_limit": c.id, "task": f"{ex.task.rstrip()}\nKnown limit: this query goes wrong on “{c.name}”. {c.story}"}}],
                evidence=evidence(b, reference, c)))

    new = [f for f in q.features(reference) if f not in ex.taught and not introduced(f, ex.task)]
    if new:
        names = " and ".join(new)
        hints = "\n".join(f"Hint: {q.FEATURES[f][1]}" for f in new)
        findings.append(finding(
            "taught", f"The answer needs {names}, and no earlier lesson teaches {'it' if len(new) == 1 else 'them'}",
            "The learner would meet this here for the first time, without a word about it.",
            [{"label": "Add a hint to the task", "patch": {"task": f"{ex.task.rstrip()}\n{hints}"}},
             {"label": "It was taught earlier", "patch": {"taught": [*ex.taught, *new]}}]))

    open_limits = []
    for lim in q.limits(reference):
        has, exact = told(lim, ex.task)
        if float(lim.number) in (0, 1) or has and exact:
            continue
        open_limits.append(lim)
        n = lim.number
        findings.append(finding(
            "told", f"The task never says the number {n}" if not has else f"The task does not say if {n} itself counts",
            f"The answer has `{lim.what} {lim.op} {n}`. " + (
                "A learner can only guess it, and another number is a fair answer until the task names one." if not has
                else f"A learner who writes `{q.FLIP[lim.op]} {n}` has read the same task."),
            [{"label": "Say it in the task", "patch": {"task": f"{ex.task.rstrip()}\n{limit_sentence(lim)}"}}]))

    built = value_logs(b, reference, key)
    if not open_limits:
        built = edge_logs(b, reference, key) + built
    known = {c.csv.strip() for c in ex.cases}
    for c in built:
        if c.csv.strip() not in known:
            known.add(c.csv.strip())
            while c.id in b.cases:
                c.id += "x"
            b.add(c)
            judged.append(c.id)

    fmt = format_told(ex, lesson.columns)
    ref_result = b.logs["lesson"].run(reference)
    bank = [q.Answer(a.label, a.sql, a.source, slip=a.source == "rule") for a in ex.answers]
    bank += q.rewrites(reference, ref_result.columns, ref_result.columns[key] if key is not None else "")
    bank += q.slips(reference, b.head, b.values(), (ref_result.columns, ref_result.rows))
    taken = (reference,) if reference == ex.solution else ()
    if better:
        bank.insert(0, q.Answer("Gives the answer that passes", better))
    rows = [judge(b, a, judged, key, fmt, bool(open_limits)) for a in q.unique(bank, taken)[:80]]
    rows = [r for r in rows if r]
    report["answers"] = sorted(rows, key=lambda r: ORDER.index(r["group"]))

    if not better:
        findings += checker_findings(b, rows, reference, key, judged, fmt)
    return finish(b, report, judged, reference, waiting=bool(better))


ORDER = ["wrong passes", "right fails", "guess", "no log tells", "fair", "wrong fails", "right passes", "does not run"]


def q_repair(b: Bench, ex: Exercise) -> dict | None:
    found = repair(b)
    return {"label": "Use the answer that passes", "patch": {"solution": found}} if found else None


def accepts(b: Bench, sql: str, key: int, runs_on: list[str], columns: bool, order: bool, contains: list[str]) -> bool:
    return passes_text(sql, contains) and all(
        same(b.logs[i].run(sql), b.logs[i].run(b.ex.solution), key, columns, order) for i in ["lesson", *runs_on])


def judge(b: Bench, a: q.Answer, judged: list[str], key: int | None, fmt: dict,
          open_number: bool) -> dict | None:
    ck = b.ex.checker
    first = b.logs["lesson"].run(a.sql)
    if first.error and a.source == "rule":
        return None
    row = {"label": a.label, "sql": a.sql, "source": a.source, "error": first.error, "why": "", "log": ""}
    if first.error:
        return row | {"checker": "wrong", "fact": "does not run", "group": "does not run", "why": first.error}
    says = accepts(b, a.sql, key or 0, ck.runs_on, ck.columns, ck.order, ck.contains)
    row["checker"] = "right" if says else "wrong"
    failed = [i for i in judged if not column_of(b.logs[i].run(a.sql), b.cases[i].expected)]
    if not failed and b.key(a.sql, judged) is None:
        failed = judged[-1:]
    if failed:
        by_hand = [i for i in failed if b.cases[i].kind != "edge"] or failed
        row |= {"fact": "wrong", "log": b.cases[by_hand[0]].name,
                "why": f"On “{b.cases[by_hand[0]].name}” it {explain(b, a.sql, by_hand[0], None)}."}
        return row | {"group": "wrong passes" if says else "wrong fails"}
    if a.slip:
        number = open_number and re.match(r"(Uses|Writes) [<>=]* ?\d", a.label)
        return row | ({"fact": "a fair guess", "group": "guess", "why": "The task leaves the number open."} if number else
                      {"fact": "no log tells", "group": "no log tells",
                       "why": "It gives the model answer's result on all logs here. Add a log where it goes wrong, if there is one."})
    if says:
        return row | {"fact": "right", "group": "right passes"}
    fair = accepts(b, a.sql, key or 0, ck.runs_on, ck.columns and fmt["columns"], ck.order and fmt["order"], fmt["contains"])
    reasons = []
    base = {"columns": False, "order": False, "contains": []}
    if not passes_text(a.sql, ck.contains):
        reasons.append("the text " + ", ".join(t for t in ck.contains if not passes_text(a.sql, [t])))
    if ck.columns and not accepts(b, a.sql, key or 0, ck.runs_on, **(base | {"columns": True})):
        reasons.append("the same columns")
    if ck.order and not accepts(b, a.sql, key or 0, ck.runs_on, **(base | {"order": True})):
        reasons.append("the same order")
    why = f"It names the right ones in all {len(judged)} logs. The checker insists on {' and '.join(reasons) or 'the model result'}."
    if not fair:
        return row | {"fact": "right", "group": "fair", "why": why + " The task asks for that."}
    return row | {"fact": "right", "group": "right fails", "why": why}


def checker_findings(b: Bench, rows: list[dict], reference: str, key: int | None, judged: list[str], fmt: dict) -> list[dict]:
    ex, ck, out = b.ex, b.ex.checker, []
    unfair = [r for r in rows if r["group"] == "right fails"]
    if unfair:
        patch, say = ck.model_dump(), []
        columns = b.logs["lesson"].run(reference).columns
        if ck.columns and not fmt["columns"]:
            patch["columns"] = False
            say.append(f"Return the columns {', '.join(columns)}.")
        if ck.order and not fmt["order"]:
            patch["order"] = False
            say.append(order_sentence(reference))
        extra = [t for t in ck.contains if t not in fmt["contains"]]
        if extra:
            patch["contains"] = fmt["contains"]
            say.append(f"Use {', '.join(extra)}.")
        out.append(finding(
            "unfair", f"The checker marks {count(len(unfair), 'right answer')} wrong",
            "They report the right ones and fail on something the task does not ask for: "
            + "; ".join(r["label"].lower() if r["source"] == "rule" else r["label"] for r in unfair[:3]) + ".",
            [{"label": "Loosen the checker", "patch": {"checker": patch}},
             {"label": "Ask for it in the task", "patch": {"task": ex.task.rstrip() + "\n" + " ".join(say)}}]))
    slipped = [r for r in rows if r["group"] == "wrong passes"]
    if slipped:
        spare = [i for i in judged if i != "lesson" and i not in ck.runs_on]
        chosen = smallest(b, [r["sql"] for r in slipped], spare, key or 0)
        new = [b.cases[i] for i in chosen]
        patch = {"checker": ck.model_dump() | {"runs_on": [*ck.runs_on, *chosen]}}
        have = {c.id for c in ex.cases}
        made = [c.model_dump() for c in new if c.id not in have]
        if made:
            patch["add_cases"] = made
        names = " and ".join(f"“{c.name}”" for c in new)
        out.append(finding(
            "loose", f"The checker marks {count(len(slipped), 'wrong answer')} right",
            f"It looks at {'the lesson log only' if not ck.runs_on else f'{len(ck.runs_on) + 1} logs'}, and there they give the same result. "
            f"First: {slipped[0]['label'][0].lower() + slipped[0]['label'][1:]}. {slipped[0]['why']}",
            [{"label": f"Also check on {count(len(new), 'log')}", "patch": patch}] if new else [],
            note=f"{names} {'is' if len(new) == 1 else 'are'} {'the fewest logs that' if len(new) < 5 else 'logs that together'} catch them." if new else ""))
    return out


def order_sentence(sql: str) -> str:
    ts = q.tokens(sql)
    found = q.clauses(ts, "ORDER")
    return f"Sort with {q.text(ts[slice(*found[-1])])}." if found else "Sort the result."


def smallest(b: Bench, answers: list[str], spare: list[str], key: int) -> list[str]:
    ck = b.ex.checker
    catches = {i: {s for s in answers if not same(b.logs[i].run(s), b.logs[i].run(b.ex.solution), key, ck.columns, ck.order)}
               for i in spare}
    goal = set().union(*catches.values()) if catches else set()
    for size in range(1, 4):
        for combo in combinations(spare, size):
            if set().union(*(catches[i] for i in combo)) == goal and goal:
                return list(combo)
    # No three are enough, so four are the fewest. Five or more may not be, and the finding then does not say so.
    chosen, left = [], set(goal)
    while left:
        best = max(spare, key=lambda i: len(catches[i] & left))
        chosen.append(best)
        left -= catches[best]
    return chosen


def evidence(b: Bench, sql: str, c: Case) -> dict:
    head, rows = read_csv(c.csv, c.name)
    return {"log": c.name, "columns": head, "rows": rows[:8], "more": max(0, len(rows) - 8),
            "expected": c.expected, "got": table(b.logs[c.id].run(sql))}


def count(n: int, noun: str) -> str:
    return f"{n} {noun}" + ("" if n == 1 else "s")


def finding(kind: str, title: str, text: str, fixes: list[dict], **more) -> dict:
    return {"kind": kind, "title": title, "text": text, "fixes": fixes, **more}


def finish(b: Bench, report: dict, judged: tuple | list = (), reference: str = "", waiting: bool = False) -> dict:
    rows, findings = report["answers"], report["findings"]
    groups = {g: sum(r["group"] == g for r in rows) for g in ORDER}
    report["counts"] = groups
    ref = reference or b.ex.solution
    for i, c in b.cases.items():
        res = b.logs[i].run(b.ex.solution)
        report["cases"].append(c.model_dump() | {
            "passes": bool(column_of(res, c.expected)), "checked": i == "lesson" or i in b.ex.checker.runs_on,
            "built": i != "lesson" and all(i != x.id for x in b.ex.cases),
            "says": "" if column_of(res, c.expected) else explain(b, b.ex.solution, i, None)})
    report["waiting"] = waiting
    report["reference"] = ref
    report["ready"] = not findings
    report["verdict"] = findings[0]["title"] if findings else "Ready for learners"
    tried = sum(r["group"] != "does not run" for r in rows)
    report["summary"] = f"{count(tried, 'learner answer')} run on {count(max(1, len(judged)), 'log')}"
    return report


def apply(ex: Exercise, patch: dict) -> Exercise:
    """What a fix button does to the draft."""
    data = ex.model_dump()
    for name in ("task", "solution", "taught", "checker"):
        if name in patch:
            data[name] = patch[name]
    data["cases"] += patch.get("add_cases", [])
    for c in data["cases"]:
        if c["id"] == patch.get("case_limit"):
            c["limit"] = True
    return Exercise.model_validate(data)
