"""The underwriting memo: facts come from code, a model may phrase them, and a draft is used only if every number traces to a fact."""

from __future__ import annotations

import re

from . import llm


def money(n: float) -> str:
    return f"${n:,.0f}" if n >= 0 else f"-${abs(n):,.0f}"


def facts(res: dict, name: str) -> list[dict]:
    out: list[dict] = []

    def add(label: str, display: str) -> None:
        out.append({"id": f"F{len(out) + 1}", "label": label, "display": display})

    ent = next((s for s in res["steps"] if s["id"] == "entity"), None)
    if ent and ent.get("facts"):
        f = ent["facts"]
        add("Entity", f"{f['legal_name']}, {f['state']}, formed {f['formed']}, {f['years']} years in business")
    scr = next((s for s in res["steps"] if s["id"] == "screening"), None)
    if scr:
        hits = res.get("hits", [])
        open_ = [h for h in hits if not h.get("disposition")]
        add("Screening", f"{len(hits)} possible list matches, {len(open_)} unresolved" + ("".join(f"; {h['owner']} resembles {h['watch_name']} at {h['score']:.2f}" for h in open_)))
    sp = res.get("spread") or {}
    if sp:
        yrs = [y for y in sp["years"] if sp["ratios"][y].get("revenue")]
        if yrs:
            y = yrs[-1]
            r = sp["ratios"][y]
            add("Revenue", f"{money(r['revenue'])} in {y}" + (f", {r['growth'] * 100:.1f}% growth on the year before" if r.get("growth") is not None else ""))
            add("Cash earnings", f"EBITDA {money(r['ebitda'])}, net income {money(r['net_income'])} in {y}")
            if r.get("dscr") is not None:
                add("Debt service coverage", f"{r['dscr']:.2f}x in {y}")
            if r.get("leverage") is not None:
                add("Leverage", f"liabilities are {r['leverage']:.2f}x equity in {y}")
            if r.get("current_ratio") is not None:
                add("Liquidity", f"current ratio {r['current_ratio']:.2f}x in {y}")
        add("Tie-out", f"{len(sp['findings'])} printed totals do not tie")
    add("Decision by code", f"{res['outcome']}" + (": " + "; ".join(r["text"] for r in res["reasons"][:3]) if res["reasons"] else ""))
    return out


def template(name: str, fs: list[dict]) -> str:
    by = {f["label"]: f for f in fs}

    def c(label: str) -> str:
        return f"[{by[label]['id']}]" if label in by else ""

    parts = []
    if "Entity" in by:
        parts.append(f"Entity on file: {by['Entity']['display']} {c('Entity')}.")
    if "Revenue" in by:
        parts.append(f"Revenue was {by['Revenue']['display']} {c('Revenue')}, with {by['Cash earnings']['display']} {c('Cash earnings')}.")
    ratios = [f"{k.lower()} {by[k]['display']} {c(k)}" for k in ("Debt service coverage", "Leverage", "Liquidity") if k in by]
    if ratios:
        parts.append("On the balance sheet: " + "; ".join(ratios) + ".")
    if "Screening" in by:
        parts.append(f"Screening: {by['Screening']['display']} {c('Screening')}.")
    parts.append(f"The workflow's decision is {by['Decision by code']['display']} {c('Decision by code')}.")
    return " ".join(parts)


NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")


def _nums(text: str) -> set[str]:
    return {n.replace(",", "").rstrip(".") for n in NUM.findall(re.sub(r"\[F\d+\]", "", text))}


JUDGMENT = re.compile(r"\b(healthy|strong|robust|weak|poor|risky|safe|sound|solid|adequate|concern\w*|recommend\w*|approv\w*|reject\w*|declin\w*|within|exceed\w*|above|below|limit\w*|polic\w*|should|must|acceptable)\b", re.I)


def grounded(memo: str, fs: list[dict]) -> tuple[bool, str]:
    """A draft is kept only if it states facts: every number is in a fact, every sentence cites one, and it judges nothing."""
    allowed = set()
    for f in fs:
        allowed |= _nums(f["display"])
    ids = {f["id"] for f in fs}
    bad = sorted(_nums(memo) - allowed)
    if bad:
        return False, "numbers that are in no fact: " + ", ".join(bad[:5])
    sentences = [x for x in re.split(r"(?<=[.!?])\s+", memo.strip()) if x]
    uncited = [x for x in sentences if not re.search(r"\[F\d+\]", x)]
    cited = set(re.findall(r"\[(F\d+)\]", memo))
    if not cited or not cited <= ids:
        return False, "missing or unknown fact citations"
    if uncited:
        return False, f"{len(uncited)} sentence(s) cite no fact"
    j = JUDGMENT.search(memo)
    if j:
        return False, f"it makes a judgment ('{j.group(0)}'); comparing a number with policy and deciding belong to code"
    return True, "every number traces to a fact, every sentence cites one, and nothing is judged"


def draft_with_model(name: str, fs: list[dict], visitor: str) -> tuple[str, dict]:
    prompt = "Write a short underwriting memo of plain statements, one sentence per fact. Copy numbers exactly. End every sentence with its fact id in square brackets like [F2]. Do not compare any number with a limit, do not say whether anything is good or bad, and do not recommend a decision.\nFacts:\n" + "\n".join(f"[{f['id']}] {f['label']}: {f['display']}" for f in fs)
    return llm.chat("You write short, factual credit memos. Never add a number that is not in the facts.", prompt, visitor, 260)
