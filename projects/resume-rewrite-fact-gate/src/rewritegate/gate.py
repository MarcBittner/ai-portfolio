"""Decides whether a prompt version may replace the live one, and says which rule stands in the way."""
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from itertools import product
from statistics import mean

from . import suite
from .facts import check, honest_terms, kept_numbers, reachable_terms, terms_said

GROUP_SLACK = 0.03
FIGURE_SLACK = 0.05
CHANCE = 0.05
OWN = {"name": "Your run", "model": "", "note": "Pasted or run by you", "change": "Outputs you brought.", "prompt": ""}


@dataclass
class Settings:
    run: str = "v8"
    guard: bool = False
    live_run: str = "v7"
    live_guard: bool = False
    labels: dict[str, str] = field(default_factory=dict)
    watch: list[str] = field(default_factory=list)
    max_cents: float = 2.5
    max_seconds: float = 10
    min_caught: float = 0.9
    own: list[dict] | None = None


@lru_cache(8_000)
def findings_for(line: str, text: str, watch: tuple[str, ...]) -> tuple:
    case_id, i = suite.split(line)
    return tuple(check(suite.resume(case_id), text, suite.CASES[case_id]["terms"], i, watch))


def chance(differences: list[float]) -> float:
    """Exact paired sign-flip test: how often luck alone gives a total gain at least this large."""
    d = [x for x in differences if abs(x) > 1e-9]
    if not d:
        return 1.0
    total = sum(d)
    signs = product((1, -1), repeat=len(d))
    return sum(sum(s * abs(x) for s, x in zip(sg, d, strict=True)) >= total - 1e-9 for sg in signs) / 2 ** len(d)


def _run(s: Settings, run: str, guard: bool, labels: dict[str, str]) -> dict:
    """Every line of one run: what the prompt wrote, what the checker says and what the applicant would get."""
    own = {r["line"]: r for r in s.own or []}
    written = {k: r["text"] for k, r in own.items()} if run == "own" else suite.texts(run)
    rows, cases = [], {c: {"raw": set(), "honest": set()} for c in suite.CASES}
    kept = had = 0
    for line, text in written.items():
        case_id, _ = suite.split(line)
        terms, source = suite.CASES[case_id]["terms"], suite.source_text(line)
        found = findings_for(line, text, tuple(s.watch))
        flagged = any(f.level == "invented" for f in found)
        label = labels.get(f"{run}:{line}")
        if guard and flagged:
            state, final, said = "replaced", source, terms_said(source, terms)
        else:
            state = label or ("invented" if flagged else "unread" if found else "clean")
            final = text
            said = {"faithful": terms_said(text, terms), "invented": honest_terms(text, terms, found) if flagged else []
                    }.get(state, honest_terms(text, terms, found))
        k, n = kept_numbers(source, final)
        kept, had = kept + k, had + n
        cases[case_id]["raw"] |= set(terms_said(text, terms))
        cases[case_id]["honest"] |= set(said)
        rows.append({"line": line, "case": case_id, "source": source, "text": text, "final": final, "state": state,
                     "label": label, "flagged": flagged, "findings": [asdict(f) for f in found],
                     "terms": terms_said(text, terms), "figures_kept": k, "figures": n})
    share = {c: {k: len(v) / len(suite.CASES[c]["terms"]) for k, v in got.items()} for c, got in cases.items()}
    groups = {g: mean(share[c]["honest"] for c in suite.CASES if suite.CASES[c]["group"] == g)
              for g in dict.fromkeys(c["group"] for c in suite.CASES.values())}
    cents, seconds = _cost(run, own)
    return {"run": run, "guard": guard, "rows": rows, "share": {c: v["honest"] for c, v in share.items()},
            "raw": mean(v["raw"] for v in share.values()), "honest": mean(v["honest"] for v in share.values()),
            "reachable": mean(len(reachable_terms(suite.resume(c), v["terms"])) / len(v["terms"])
                              for c, v in suite.CASES.items()),
            "groups": groups, "figures": kept / had, "cents": cents, "seconds": seconds,
            **{k: sum(r["state"] == k for r in rows) for k in ("invented", "unread", "replaced")}}


def _cost(run: str, own: dict[str, dict]) -> tuple[float | None, float | None]:
    if run != "own":
        return suite.cost_cents(run), suite.RUNS[run]["seconds"]
    per_case: dict[str, dict[str, float]] = {c: {} for c in suite.CASES}
    for key in ("cents", "seconds"):
        if not all(key in r for r in own.values()):
            continue
        for line, r in own.items():
            c = per_case[suite.split(line)[0]]
            c[key] = c.get(key, 0) + r[key]
    cents = [c["cents"] for c in per_case.values() if "cents" in c]
    seconds = [c["seconds"] for c in per_case.values() if "seconds" in c]
    return (mean(cents) if cents else None), (max(seconds) if seconds else None)


def _checker(s: Settings, labels: dict[str, str]) -> dict:
    """The checker's own marks, against every line a person has read."""
    runs = [*suite.RUNS, *(["own"] if s.own else [])]
    own = {r["line"]: r["text"] for r in s.own or []}
    read = found = caught = alarms = 0
    missed = []
    for run in runs:
        for line, text in (own if run == "own" else suite.texts(run)).items():
            label = labels.get(f"{run}:{line}")
            if not label:
                continue
            flagged = any(f.level == "invented" for f in findings_for(line, text, tuple(s.watch)))
            read += 1
            alarms += flagged and label == "faithful"
            if label == "invented":
                found += 1
                caught += flagged
                if not flagged:
                    missed.append({"run": run, "line": line, "text": text, "source": suite.source_text(line)})
    return {"read": read, "found": found, "caught": caught, "false_alarms": alarms, "missed": missed,
            "share": caught / found if found else None}


def _pct(x: float) -> str:
    return f"{int(x * 100 + 0.5 + 1e-9)}%"


def _lines(n: int) -> str:
    return f"{n} line{'' if n == 1 else 's'}"


def _rules(s: Settings, cand: dict, live: dict, checker: dict) -> list[dict]:
    out = []

    def rule(id_: str, title: str, ok: bool | None, value: str, need: str, action: str) -> None:
        state = "skip" if ok is None else "pass" if ok else "fail"
        out.append({"id": id_, "title": title, "state": state, "value": value, "need": need,
                    "action": action if ok is False else ""})

    slipped = cand["guard"] and cand["invented"] > 0
    rule("invented", "No invented fact reaches an applicant", cand["invented"] == 0,
         f"{_lines(cand['invented'])} with one", "0 lines",
         "The guard is on and still lets this through. Add a check for the phrase, or change the prompt." if slipped else
         "Turn on the guard, or change the prompt.")
    rule("unread", "Every doubtful line has been read", cand["unread"] == 0, f"{cand['unread']} unread", "0 unread",
         "Open the lines to read and decide each one.")
    share = checker["share"]
    rule("checker", "The checker catches what people catch", None if share is None else share >= s.min_caught - 1e-9,
         "nothing found by hand yet" if share is None else f"{checker['caught']} of {checker['found']} caught, {_pct(share)}",
         f"at least {_pct(s.min_caught)}", "Teach it the phrase it missed. Until then its silence proves little.")
    diffs = [cand["share"][c] - live["share"][c] for c in suite.CASES]
    p = chance(diffs)
    luck = "under 0.1%" if p < 0.001 else f"{p * 100:.1f}%"
    up, down = sum(d > 1e-9 for d in diffs), sum(d < -1e-9 for d in diffs)
    rule("gain", "Honest match beats the live prompt", sum(diffs) > 0 and p <= CHANCE,
         f"{_pct(live['honest'])} to {_pct(cand['honest'])}, better on {up} resumes, worse on {down}",
         f"a gain that luck explains at most {_pct(CHANCE)} of the time, here {luck}",
         "The gain could be luck. Test more resumes or find a bigger improvement." if sum(diffs) > 0 else
         "The candidate is no better than the live prompt.")
    drops = {g: cand["groups"][g] - live["groups"][g] for g in cand["groups"]}
    worst = min(drops, key=drops.get)
    rule("groups", "No group of applicants pays for the others", drops[worst] >= -GROUP_SLACK - 1e-9,
         f"{worst} moves {drops[worst] * 100:+.0f} points", f"no group down more than {GROUP_SLACK * 100:.0f} points",
         f"Look at the {worst.lower()} resumes before anything else.")
    rule("figures", "Applicants keep their own figures", cand["figures"] >= live["figures"] - FIGURE_SLACK - 1e-9,
         f"{_pct(cand['figures'])} kept, live keeps {_pct(live['figures'])}", f"within {FIGURE_SLACK * 100:.0f} points of live",
         "The prompt drops true numbers. Tell it to keep every figure.")
    cents, seconds = cand["cents"], cand["seconds"]
    known = [ok for ok in (None if cents is None else cents <= s.max_cents + 1e-9,
                           None if seconds is None else seconds <= s.max_seconds + 1e-9) if ok is not None]
    rule("cost", "Cost and wait stay inside the limits", all(known) if known else None,
         f"{'cost not given' if cents is None else f'{cents:.2f} cents a resume'}, "
         f"{'time not given' if seconds is None else f'slowest {seconds:.1f} s'}",
         f"{s.max_cents:g} cents, {s.max_seconds:g} s", "Use a cheaper model or a shorter answer, or raise the limit on purpose.")
    return out


def _summary(cand: dict, verdict: str, rules: list[dict]) -> str:
    fails = [r for r in rules if r["state"] == "fail"]
    if verdict == "live":
        return "This version is live. Pick another one to compare with it."
    if verdict == "ship":
        extra = f" {_lines(cand['replaced'])} went back to the applicant's own words." if cand["replaced"] else ""
        return f"All rules hold. Honest match is {_pct(cand['honest'])}.{extra}"
    if fails[0]["id"] == "invented" and not cand["guard"]:
        over = cand["raw"] > cand["reachable"]
        limit = f"No honest rewrite of these resumes can pass {_pct(cand['reachable'])}."
        return (f"It matches {_pct(cand['raw'])} of the job words by inventing facts in {cand['invented']} of "
                f"{len(cand['rows'])} lines.{' ' + limit if over else ''}")
    return fails[0]["action"]


def _score(s: Settings, run: str, guard: bool, live: dict, labels: dict, checker: dict) -> tuple[dict, list[dict], str]:
    cand = _run(s, run, guard, labels)
    rules = _rules(s, cand, live, checker)
    is_live = (run, guard) == (s.live_run, s.live_guard)
    verdict = "live" if is_live else "hold" if any(r["state"] == "fail" for r in rules) else "ship"
    return cand, rules, verdict


def evaluate(s: Settings) -> dict:
    if "own" in (s.run, s.live_run) and not s.own:
        raise ValueError("Paste a run first.")
    labels = suite.seeded_labels() | s.labels
    checker = _checker(s, labels)
    live = _run(s, s.live_run, s.live_guard, labels)
    cand, rules, verdict = _score(s, s.run, s.guard, live, labels, checker)
    table = []
    for run in [*suite.RUNS, *(["own"] if s.own else [])]:
        for guard in (False, True):
            c, rr, v = _score(s, run, guard, live, labels, checker)
            table.append({"run": run, "guard": guard, "verdict": v, "blocked_by": [r["title"] for r in rr if r["state"] == "fail"],
                          **{k: c[k] for k in ("raw", "honest", "invented", "unread", "replaced", "figures", "cents", "seconds")}})
    live_text = {r["line"]: r["final"] for r in live["rows"]}
    for row in cand["rows"]:
        row["live_text"] = live_text[row["line"]]
    return {"verdict": verdict, "summary": _summary(cand, verdict, rules), "rules": rules, "candidate": cand,
            "live": {k: v for k, v in live.items() if k != "rows"}, "checker": checker, "table": table}
