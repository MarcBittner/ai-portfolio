"""Runs one study end to end: source -> interview -> code -> analyse -> simulate -> report."""

import statistics
from collections import Counter

from . import guard, llm, panel, report, simulate, store
from .coding import code_answer, parse_model_codes
from .data import QUESTIONS, THEMES

SYSTEM_CODE = ("You code interview answers into exactly one theme from: " + ", ".join(THEMES) +
               ". Reply with one line per answer formatted `ID: theme` and nothing else.")
SYSTEM_REPORT = ("You write three plain sentences summarising a market study. Use only the numbers and "
                 "respondent ids you are given; cite an id like [R03]. No other figures.")


def run(brief: str, price: float, n: int, vagueness: float | None, session: str, visitor: str = "",
        inject_fault: bool = False, use_model: bool = True) -> dict:
    verdict = guard.check_brief(brief, n)
    if verdict["verdict"] != "allow":
        store.log(session, verdict["verdict"], brief[:120])
        return {"guard": verdict}

    members = panel.source_panel(n, vagueness=vagueness)
    transcripts = [panel.interview(r, price) for r in members]
    pids = {t["id"] for t in transcripts}

    for t in transcripts:
        c = code_answer(t["driver_text"])
        t["coding"] = {**c, "source": "codebook" if c["theme"] else "none"}
        t["max_price"] = panel.extract_max_price(t["answers"][2])

    model_note = {"tier": "not used", "label": "all answers placed by the codebook", "accepted": 0, "asked": 0}
    open_rows = [t for t in transcripts if t["coding"]["theme"] is None]
    if open_rows and use_model:
        prompt = "\n".join(f"{t['id']}: {t['driver_text']}" for t in open_rows)
        res = llm.chat(SYSTEM_CODE, prompt, visitor)
        accepted = parse_model_codes(res["text"], {t["id"] for t in open_rows}) if res["ok"] else {}
        for t in open_rows:
            if t["id"] in accepted:
                t["coding"] = {"theme": accepted[t["id"]], "confidence": 0.6, "evidence": [],
                               "source": f"model ({res['tier']})"}
        model_note = {"tier": res["tier"], "label": res["label"], "accepted": len(accepted),
                      "asked": len(open_rows)}

    overrides = store.overrides(session)
    for t in transcripts:
        if t["id"] in overrides:
            t["coding"] = {"theme": overrides[t["id"]], "confidence": 1.0, "evidence": [],
                           "source": "human override"}

    coded = [t for t in transcripts if t["coding"]["theme"]]
    counts = Counter(t["coding"]["theme"] for t in coded)
    themes = [{"theme": k, "n": v, "pct": round(100 * v / len(coded), 1)} for k, v in counts.most_common()]
    intents = [t["intent"] for t in transcripts]
    seg_rows: dict[str, list[int]] = {}
    for t in transcripts:
        seg_rows.setdefault(t["segment"], []).append(t["intent"])

    sim_rows = [{"segment": t["segment"], "stated_max": t["max_price"] or t["stated_max"]}
                for t in transcripts]
    sim = simulate.simulate(sim_rows)
    at = min(sim["curve"], key=lambda c: abs(c["price"] - price))
    analysis = {
        "n": len(transcripts), "price": price,
        "mean_intent": round(statistics.fmean(intents), 1),
        "top2_pct": round(100 * sum(i >= 4 for i in intents) / len(intents), 1),
        "themes": themes, "uncoded": len(transcripts) - len(coded),
        "by_segment": [{"segment": s, "n": len(v), "mean_intent": round(statistics.fmean(v), 1)}
                       for s, v in seg_rows.items()],
        "adoption_pct": at["adoption_pct"], "adoption_lo": at["lo_pct"],
        "adoption_hi": at["hi_pct"], "best_price": sim["best_price"],
    }
    facts = report.facts_for(analysis)
    quote = next((t["id"] for t in transcripts if t["coding"]["theme"] == facts["top_theme"]), None)

    draft, draft_src = None, {"tier": "not used", "label": "code-written report"}
    if inject_fault:
        draft = report.FAULTY_DRAFT.format(
            mean_wrong=round(facts["mean_intent"] + 1.1, 1), top_theme=facts["top_theme"],
            rid=quote or "R01", adopt_wrong=round(facts["adoption_pct"] * 2.6))
        draft_src = {"tier": "injected", "label": "deliberately faulty draft (demo of the verifier)"}
    elif use_model:
        res = llm.chat(SYSTEM_REPORT, f"Facts: {facts}. Allowed ids: {sorted(pids)[:12]}", visitor)
        if res["ok"]:
            draft, draft_src = res["text"], {"tier": res["tier"], "label": res["label"]}
        else:
            draft_src = {"tier": res["tier"], "label": res["label"] + "; code-written report shown"}

    verification = report.verify(draft, facts, pids) if draft else {"kept": [], "removed": []}
    code_lines = report.deterministic_report(facts, [quote] if quote else [])
    store.log(session, "run", f"n={n} price={price} uncoded={analysis['uncoded']} "
              f"removed={len(verification['removed'])}")
    return {
        "guard": verdict, "questions": QUESTIONS, "transcripts": transcripts, "analysis": analysis,
        "model_coding": model_note, "simulation": sim,
        "report": {"draft_source": draft_src, "model_sentences_kept": verification["kept"],
                   "removed_by_verifier": verification["removed"], "code_sentences": code_lines,
                   "facts": facts},
    }
