"""Run report: code computes every number; the model explains the flaky clusters and the
capacity bottleneck and ranks the proposed changes. Its text is rejected if it cites a
number, pool, test, image or change id that the code did not supply."""

from __future__ import annotations

import re

from farm import llm
from farm.data import Pool
from farm.detect import detect, noisy_tests
from farm.flaky import TESTS
from farm.planner import Change, plan
from farm.sim import simulate_all

SYSTEM = ("You are a senior infrastructure engineer running a browser, iOS-simulator and "
          "Android-emulator test farm. Use only the facts given. Do not invent numbers, pool "
          "names, test names or change ids. Be terse.")


def facts(pools: list[Pool]) -> dict:
    return {"findings": detect(pools), "changes": plan(pools), "noisy": noisy_tests(pools),
            "run": simulate_all(pools)}


def prompt_text(f: dict) -> str:
    lines = [f"A run of {f['run']['sessions']} sessions costs ${f['run']['cost_month_usd']:,.0f} "
             f"a month across the pools. Findings:"]
    for x in f["findings"]:
        lines.append(f"- {x['id']} in {x['pool']}: {x['evidence']}")
    if f["noisy"]:
        lines.append(f"Tests that flake everywhere with no cluster: {', '.join(f['noisy'])}.")
    lines.append("Proposed changes: " + "; ".join(
        f"{c.id} {c.title}" for c in f["changes"]) + ".")
    lines.append("Write 2 sentences on why the flaky clusters happened and 1 sentence on "
                 "the capacity bottleneck. Then rank the changes, most valuable first, as "
                 "lines starting with '- ' naming the change id and one reason.")
    return "\n".join(lines)


def offline_text(f: dict) -> str:
    img = next((x for x in f["findings"] if x["id"] == "flaky-image"), None)
    den = next((x for x in f["findings"] if x["id"] == "flaky-density"), None)
    ios = next((x for x in f["findings"] if x["id"] == "queue-bottleneck"), None)
    parts = []
    if img and den:
        parts.append(
            f"The flaky tests are not random: {img['cluster']['failures']} of "
            f"{img['cluster']['runs']} runs fail on {img['cluster']['value']} and "
            f"{den['cluster']['failures']} of {den['cluster']['runs']} fail at high slot "
            f"density, against {img['cluster']['rest_rate']:.1%} and "
            f"{den['cluster']['rest_rate']:.1%} elsewhere, so the cause is the farm, "
            f"not the tests.")
    if ios:
        parts.append(f"{ios['pool']} is short of capacity: {ios['evidence']}")
    rank = {c.id: c for c in f["changes"]}
    order = sorted(rank, key=lambda i: _score(rank[i]))
    body = "\n".join(f"- {i}: {rank[i].title} ({_why(rank[i])})" for i in order)
    return " ".join(parts) + "\n" + body


def _score(c: Change) -> int:
    return {"queue-bottleneck": 0, "flaky-image": 1, "flaky-density": 2, "cold-start-tax": 3,
            "idle-capacity": 4}[c.resolves[0]]


def _why(c: Change) -> str:
    return {"queue-bottleneck": "clears the SLO miss on the slowest pool",
            "flaky-image": "removes a whole failure cluster at the lowest cost",
            "flaky-density": "stops timeouts but costs more workers",
            "cold-start-tax": "buys latency with always-on workers",
            "idle-capacity": "saves money without breaking the SLO"}[c.resolves[0]]


_NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")
_CID = re.compile(r"\b[CX]\d+\b")


def grounded(text: str, prompt: str, pools: list[Pool], tests: set[str]) -> tuple[bool, str]:
    body = re.sub(r"(?m)^\s*\d+[.)]\s*", "", text)
    stripped = _CID.sub("", body)
    allowed = {x.replace(",", "") for x in _NUM.findall(prompt)}
    for x in _NUM.findall(stripped):
        if x.replace(",", "") not in allowed:
            return False, f"cites {x}, which the code did not compute"
    ids = set(_CID.findall(prompt))
    for cid in _CID.findall(body):
        if cid not in ids:
            return False, f"names unknown change {cid}"
    known = {p.name for p in pools} | tests | {i for p in pools for i in p.images}
    prefixes = {k.split("-")[0].split("_")[0] for k in known}
    for w in re.findall(r"\b[a-z0-9]+(?:[-_][a-z0-9]+)+\b", body.lower()):
        if w.split("-")[0].split("_")[0] in prefixes and w not in known \
                and w not in prompt.lower():
            return False, f"names unknown item {w}"
    if len(body) < 80:
        return False, "answer too short"
    return True, "ok"


def draft(pools: list[Pool], visitor: str = "") -> dict:
    f = facts(pools)
    prompt = prompt_text(f)
    tests = {t for ts in TESTS.values() for t in ts}
    source = {"kind": "deterministic", "tier": "offline", "model": "", "label":
              "deterministic template: no model answered" if not llm.configured()
              else "deterministic template: gateway offline tier or unreachable"}
    prose = offline_text(f)
    got = llm.complete(SYSTEM, prompt, visitor, max_tokens=220)
    if got:
        ok, why = grounded(got.text, prompt, pools, tests)
        if ok:
            prose = got.text
            label = got.label or ("free hosted model" if got.tier != "cache" else "cached answer")
            source = {"kind": "llm", "tier": got.tier, "label": label, "model": got.model}
        else:
            source = {"kind": "deterministic", "tier": got.tier, "model": got.model, "label":
                      f"model answer rejected by the grounding check ({why}); template shown"}
    return {"prose": prose, "source": source, "grounding_prompt": prompt,
            "changes": [{"id": c.id, "title": c.title} for c in f["changes"]]}
