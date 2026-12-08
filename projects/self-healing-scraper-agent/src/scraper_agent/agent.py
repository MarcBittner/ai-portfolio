"""The scraping agent: fetch, write or replay an extractor, validate, diagnose, repair."""

from __future__ import annotations

import difflib
import json
import re
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field

from bs4 import BeautifulSoup

from . import target
from .extract import induce, pick_formats, run_spec, spec_json, validate

PROFILES = {"bare": "scraper-agent/1.0",
            "browser": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36"}
DOWN_FOR = 120.0
Fetcher = Callable[[str, str, str], tuple[int, str]]
Llm = Callable[[str, str], dict | None]


def direct_fetcher(goal: str, variant: str, profile: str) -> tuple[int, str]:
    return target.render(goal, variant, PROFILES[profile])


@dataclass
class Memory:
    """One visitor's agent memory: cached extractors, repair log and last good data."""
    cache: dict[str, dict] = field(default_factory=dict)
    history: dict[str, list[dict]] = field(default_factory=dict)
    repairs: list[dict] = field(default_factory=list)
    override: dict[str, dict] = field(default_factory=dict)
    llm_down_until: float = 0.0

    def hist(self, goal: str) -> list[dict]:
        return self.history.setdefault(goal, target.truth(goal))


@dataclass
class Run:
    goal: str
    variant: str
    mem: Memory
    fetch: Fetcher = direct_fetcher
    llm: Llm | None = None
    paused: bool = False


def _skeleton(html: str) -> str:
    body = BeautifulSoup(html, "html.parser").body
    for t in body.find_all(["style", "script", "aside", "thead"]) if body else []:
        t.decompose()
    return re.sub(r"\s+", " ", str(body))[:650]


def propose(run: Run, html: str) -> tuple[dict | None, dict]:
    """Ask the model for an extractor; return it only if it passes validation."""
    g = target.GOALS[run.goal]
    info: dict = {"asked": run.llm is not None}
    if not run.llm:
        info["note"] = "no gateway configured"
        return None, info
    prompt = ("Write a CSS-selector extractor as JSON: {\"rows\": <selector for one record>, "
              "\"fields\": {name: <selector relative to the record>}}. Fields: "
              f"{', '.join(g['fields'])}. Page body: {_skeleton(html)}")
    if time.time() < run.mem.llm_down_until:
        info["asked"] = False
        info["note"] = "model skipped: the gateway failed a moment ago"
        return None, info
    out = run.llm("You write web scraping extractors. Reply with JSON only.", prompt)
    info.update({k: out.get(k) for k in ("tier", "label", "ms")} if out else {})
    if not out or out.get("error"):
        run.mem.llm_down_until = time.time() + DOWN_FOR
        info["note"] = (out or {}).get("error", "no answer")
        return None, info
    if out.get("tier") == "offline":
        run.mem.llm_down_until = time.time() + DOWN_FOR
        info["note"] = "gateway answered from its offline tier (no model output)"
        return None, info
    m = re.search(r"\{.*\}", out["text"], re.S)
    try:
        spec = json.loads(m.group(0)) if m else None
        assert isinstance(spec, dict) and isinstance(spec.get("rows"), str)
        assert set(spec["fields"]) >= set(g["fields"]) and all(
            isinstance(spec["fields"][f], str) for f in g["fields"])
        spec = {"rows": spec["rows"], "fields": {f: spec["fields"][f] for f in g["fields"]}}
        spec = pick_formats(html, spec, run.goal, run.mem.hist(run.goal))
        res = run_spec(html, spec, g["fields"])
    except Exception as e:  # noqa: BLE001 - any malformed proposal is simply rejected
        info["note"] = f"model proposal unusable ({type(e).__name__})"
        return None, info
    issues = validate(res, run.goal, run.mem.hist(run.goal))
    if issues:
        info["note"] = "model proposal rejected by validation: " + issues[0]["detail"]
        return None, info
    info["note"] = "model proposal passed validation"
    return spec, info


def _diff(old: dict | None, new: dict) -> str:
    return "\n".join(difflib.unified_diff(spec_json(old).splitlines(), spec_json(new).splitlines(),
                                          "extractor (before)", "extractor (after)", lineterm="", n=1))


def agent(run: Run) -> Iterator[dict]:
    g = target.GOALS[run.goal]
    kinds = g["fields"]
    hist = run.mem.hist(run.goal)
    entry = run.mem.cache.get(run.goal)
    t_run = time.perf_counter()
    mark = [time.perf_counter()]
    llm_calls = [0]
    llm_ms = [0]
    n = [0]

    def step(kind: str, title: str, detail: str = "", **extra) -> dict:
        now = time.perf_counter()
        n[0] += 1
        s = {"i": n[0], "kind": kind, "title": title, "detail": detail,
             "ms": round((now - mark[0]) * 1000), **extra}
        mark[0] = time.perf_counter()
        return s

    yield step("plan", f"Goal: {g['goal']}", f"Schema: {', '.join(f'{f}:{k}' for f, k in kinds.items())}")

    profile = entry["profile"] if entry else "bare"
    status, html = run.fetch(run.goal, run.variant, profile)
    if target.is_challenge(html):
        yield step("fetch", f"Fetch with the '{profile}' client: blocked by a challenge page",
                   "Body asks for JavaScript and a human check; no data in it.", warn=True)
        profile = "browser"
        status, html = run.fetch(run.goal, run.variant, profile)
        if target.is_challenge(html):
            yield step("fail", "Still challenged with a browser-like client", "Escalate to a human.")
            yield _result(run, False, [], None, n[0], llm_calls[0], llm_ms[0], t_run)
            return
    yield step("fetch", f"Fetch OK with the '{profile}' client", f"HTTP {status}, {len(html)} bytes")

    soup = BeautifulSoup(html, "html.parser")
    yield step("perceive", f"Perceive page: {len(soup.find_all(True))} elements",
               "layout: " + ("table" if soup.find("table") else "cards"))

    spec = entry["spec"] if entry else None
    repaired = False
    if spec:
        yield step("cache", f"Plan cache hit: replay extractor v{entry['version']} (no model call)",
                   spec_json(spec))
    else:
        yield step("cache", "No cached extractor for this goal: write one")
        spec, info = propose(run, html)
        _count(info, llm_calls, llm_ms)
        if spec:
            yield step("write", "Model wrote the extractor", spec_json(spec), llm=info)
        else:
            if info.get("note"):
                yield step("llm", "Model proposal not used: " + info.get("note", ""), llm=info, warn=True)
            ind = induce(html, run.goal, hist)
            spec = ind.spec
            if spec is None:
                yield step("fail", "Could not write an extractor", ind.note)
                yield _result(run, False, [], None, n[0], llm_calls[0], llm_ms[0], t_run)
                return
            yield step("write", "Deterministic inducer wrote the extractor", spec_json(spec))

    human = run.mem.override.pop(run.goal, None)
    if human:
        spec = human
        yield step("human", "Human edit applied: validating your extractor", spec_json(spec))

    res = run_spec(html, spec, kinds)
    issues = validate(res, run.goal, hist)
    if not issues:
        yield step("validate", f"Validated: {len(res['rows'])} rows, schema ok, consistent with history")
    else:
        for i in issues:
            yield step("validate", f"Validation failed [{i['code']}]: {i['detail']}", warn=True)
        structural = res["matched"] == 0 or any(e["reason"] == "empty" for e in res["errors"])
        old = spec
        if not structural:
            yield step("diagnose", "Diagnosis: selectors still match but values changed format",
                       "Trying number and date format candidates (us / eu) against history.")
            cand = pick_formats(html, spec, run.goal, hist)
            res2 = run_spec(html, cand, kinds)
            if not validate(res2, run.goal, hist):
                spec, res, repaired = cand, res2, True
        else:
            yield step("diagnose", "Diagnosis: the page layout changed, selectors no longer match",
                       "Re-reading the page and rewriting the extractor.")
            new, info = propose(run, html)
            _count(info, llm_calls, llm_ms)
            if new:
                yield step("llm", "Model proposed a repair that passed validation", llm=info)
            else:
                if info.get("note"):
                    yield step("llm", "Model proposal not used: " + info.get("note", ""),
                               llm=info, warn=True)
                new = induce(html, run.goal, hist).spec
            if new:
                res2 = run_spec(html, new, kinds)
                if not validate(res2, run.goal, hist):
                    spec, res, repaired = new, res2, True
        if not repaired:
            yield step("fail", "Repair did not validate: nothing saved, handing over to a human",
                       "Use Take over to edit the extractor.")
            yield _result(run, False, res["rows"], old, n[0], llm_calls[0], llm_ms[0], t_run)
            return
        diff = _diff(old, spec)
        run.mem.repairs.append({"goal": run.goal, "variant": run.variant,
                                "issues": [i["code"] for i in issues], "diff": diff})
        yield step("repair", "Repaired extractor: diff below", diff, diff_view=True)
        yield step("validate", f"Re-validated: {len(res['rows'])} rows, schema ok, consistent with history")

    version = (entry["version"] + (1 if repaired or spec != entry["spec"] else 0)) if entry else 1
    run.mem.cache[run.goal] = {"spec": spec, "version": version, "profile": profile}
    run.mem.history[run.goal] = res["rows"]
    yield step("save", f"Saved extractor v{version} and the client profile to the plan cache")
    yield _result(run, True, res["rows"], spec, n[0], llm_calls[0], llm_ms[0], t_run, repaired)


def _count(info: dict, calls: list[int], ms: list[int]) -> None:
    if info.get("asked") and info.get("ms") is not None:
        calls[0] += 1
        ms[0] += info["ms"]


def _result(run: Run, ok: bool, rows: list[dict], spec: dict | None, steps: int, calls: int,
            llm_ms: int, t0: float, repaired: bool = False) -> dict:
    return {"kind": "result", "ok": ok, "repaired": repaired, "rows": rows, "spec": spec,
            "metrics": {"steps": steps, "llm_calls": calls, "llm_ms": llm_ms,
                        "total_ms": round((time.perf_counter() - t0) * 1000)},
            "matches_truth": ok and _same(rows, target.truth(run.goal))}


def _same(a: list[dict], b: list[dict]) -> bool:
    if len(a) != len(b):
        return False
    for x, y in zip(a, b, strict=True):
        for k in y:
            u, v = x.get(k), y[k]
            if isinstance(v, float) or isinstance(u, float):
                if u is None or abs(float(u) - float(v)) > 1e-6:
                    return False
            elif u != v:
                return False
    return True


def run_all(run: Run) -> list[dict]:
    return list(agent(run))
