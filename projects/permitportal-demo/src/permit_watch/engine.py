"""Joins crawl results, scoring, alerts, site comparison and hearing-prep briefs."""
from __future__ import annotations

from . import agent, corpus
from . import score as sc


def _by_jur(signals: list[dict]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {j: [] for j in corpus.JURISDICTIONS}
    for s in signals:
        out[s["jur"]].append(s)
    return out


def _milestones(sigs: list[dict], as_of: str, project: str) -> list[dict]:
    hs = [s for s in sigs if s["type"] == "hearing_scheduled" and s["attrs"]["date"] >= as_of and sc.applies(s["use"], project)]
    return [{"date": s["attrs"]["date"], "what": agent.describe(s), "signal": s["id"], "doc": s["doc"]}
            for s in sorted(hs, key=lambda s: s["attrs"]["date"])]


def _signal_view(s: dict) -> dict:
    d = corpus.doc_by_id(s["doc"])
    return {"id": s["id"], "type": s["type"], "doc": s["doc"], "date": s["date"], "quote": s["quote"],
            "confidence": s["confidence"], "summary": agent.describe(s), "title": d["title"] if d else s["doc"]}


def _impact(before: dict, after: dict) -> float:
    return abs(after["score"] - before["score"]) + abs(after["months"] - before["months"]) / 2


def compare(stage: int, project: str) -> list[dict]:
    as_of = corpus.STAGES[stage]["date"]
    cur = _by_jur(agent.all_signals(stage))
    prev = _by_jur(agent.all_signals(stage - 1)) if stage > 0 else {j: [] for j in corpus.JURISDICTIONS}
    prev_as_of = corpus.STAGES[stage - 1]["date"] if stage > 0 else as_of
    rows = []
    for j, meta in corpus.JURISDICTIONS.items():
        a = sc.score(cur[j], project, as_of)
        b = sc.score(prev[j], project, prev_as_of) if stage > 0 else None
        rows.append({"jur": j, "name": meta["name"], "score": a["score"], "band": sc.band(a["score"]),
                     "months": a["months"], "delta": (a["score"] - b["score"]) if b else None,
                     "months_delta": round(a["months"] - b["months"], 1) if b else None,
                     "moratorium": a["moratorium"], "parts": a["parts"], "month_parts": a["month_parts"],
                     "base": a["base"], "base_months": a["base_months"],
                     "milestones": _milestones(cur[j], as_of, project),
                     "signals": {s["id"]: _signal_view(s) for s in cur[j]}})
    rows.sort(key=lambda r: (-r["score"], r["months"]))
    for i, r in enumerate(rows, 1):
        r["rank"] = i
    return rows


def alerts(stage: int, project: str) -> list[dict]:
    as_of = corpus.STAGES[stage]["date"]
    cur_all = agent.all_signals(stage)
    new_ids = {s["id"] for s in agent.crawl(stage)["signals"]}
    prev = _by_jur(agent.all_signals(stage - 1)) if stage > 0 else {j: [] for j in corpus.JURISDICTIONS}
    prev_as_of = corpus.STAGES[stage - 1]["date"] if stage > 0 else as_of
    cur = _by_jur(cur_all)
    out = []
    for j, meta in corpus.JURISDICTIONS.items():
        fresh = [s for s in cur[j] if s["id"] in new_ids]
        if not fresh:
            continue
        a = sc.score(cur[j], project, as_of)
        b = sc.score(prev[j], project, prev_as_of) if stage > 0 else sc.score([], project, as_of)
        relevant = [s for s in fresh if _relevant(s, project)]
        impact = _impact(b, a)
        lead = max(relevant or fresh, key=lambda s: _weight(s))
        rel_types = {s["type"] for s in relevant}
        sev = "info"
        if impact >= 10 or (rel_types & {"moratorium_extended", "moratorium_enacted", "moratorium_lifted"}) or (
                any(s["type"] == "vote" and s["attrs"].get("result") == "denied" and s["attrs"].get("subject") == "project" for s in relevant)):
            sev = "high"
        elif impact >= 3 or (rel_types & {"vote", "hearing_scheduled", "opposition", "water_constraint", "water_mitigation"}):
            sev = "medium"
        delta = a["score"] - b["score"]
        mdelta = round(a["months"] - b["months"], 1)
        label = corpus.PROJECT_TYPES[project].lower()
        if relevant:
            brief = (f"{meta['name']}: {agent.describe(lead)}. For a {label}, the site score moves "
                     f"{b['score']} to {a['score']} ({delta:+d}) and the estimated time to approval moves {b['months']} to {a['months']} months ({mdelta:+.1f}).")
        else:
            brief = f"{meta['name']}: {agent.describe(lead)}. Recorded, but it does not change the score for a {label}; switch the project type to see where it applies."
        nxt = _milestones(cur[j], as_of, project)
        if nxt:
            brief += f" Next milestone: {nxt[0]['what']}."
        out.append({"jur": j, "name": meta["name"], "severity": sev, "headline": agent.describe(lead),
                    "delta": delta, "months_delta": mdelta, "before": b["score"], "after": a["score"],
                    "months_before": b["months"], "months_after": a["months"],
                    "signals": [_signal_view(s) for s in fresh], "relevant": bool(relevant), "brief": brief})
    order = {"high": 0, "medium": 1, "info": 2}
    out.sort(key=lambda x: (order[x["severity"]], -abs(x["delta"])))
    return out


def _relevant(s: dict, project: str) -> bool:
    if s["type"] in ("noise_limit",):
        return project in ("data_center", "industrial")
    if s["type"] in ("setback", "queue_delay") and project != "solar":
        return s["type"] == "queue_delay" and project == "data_center"
    return sc.applies(s["use"], project)


_W = {"moratorium_extended": 9, "moratorium_enacted": 9, "moratorium_lifted": 8, "vote": 7, "opposition": 6,
      "water_constraint": 6, "hearing_scheduled": 5, "queue_delay": 5, "incentive": 4, "power_capacity": 4,
      "noise_limit": 3, "setback": 3, "water_mitigation": 3}


def _weight(s: dict) -> int:
    return _W.get(s["type"], 1) + (1 if s["attrs"].get("subject") == "project" else 0)


def run(stage: int, project: str) -> dict:
    c = agent.crawl(stage)
    rows = compare(stage, project)
    new_docs = []
    for i in c["new_docs"]:
        d = corpus.DOCS[i]
        new_docs.append({"id": d["id"], "jur": d["jur"], "title": d["title"], "date": d["date"], "kind": d["kind"], "url": d["url"]})
    docs = [{"id": d["id"], "jur": d["jur"], "title": d["title"], "date": d["date"], "kind": d["kind"],
             "new": d["id"] in c["new_docs"]} for d in corpus.docs_through(stage)]
    docs += [{"id": a["id"], "jur": a["jur"], "title": a["title"], "date": a["date"], "kind": "attachment",
              "new": a["parent"] in c["new_docs"]} for a in corpus.ATTACHMENTS.values()
             if a["date"] <= corpus.STAGES[stage]["date"]]
    return {"documents": docs, "stage": corpus.STAGES[stage], "project": project, "project_label": corpus.PROJECT_TYPES[project],
            "alerts": alerts(stage, project), "sites": rows, "audit": c["entries"], "new_docs": new_docs,
            "stats": {"documents_total": len(corpus.docs_through(stage)), "documents_new": len(c["new_docs"]),
                      "signals_new": len(c["signals"]), "rejected": c["rejected"], "flagged": c["flagged"],
                      "denied": sum(1 for e in c["entries"] if e["decision"] == "deny")}}


def document(doc_id: str, stage: int) -> dict | None:
    d = corpus.doc_by_id(doc_id)
    if d is None:
        return None
    sigs = [s for s in agent.crawl_doc_signals(d)]
    return {"id": d["id"], "jur": d["jur"], "jur_name": corpus.JURISDICTIONS[d["jur"]]["name"], "title": d["title"],
            "date": d["date"], "kind": d["kind"], "text": d["text"], "url": d.get("url"),
            "signals": [{"id": s["id"], "start": s["start"], "end": s["end"], "type": s["type"],
                         "summary": agent.describe(s), "confidence": s["confidence"]} for s in sigs]}


def brief(jur: str, project: str, stage: int) -> dict:
    rows = {r["jur"]: r for r in compare(stage, project)}
    r = rows[jur]
    sigs = list(r["signals"].values())
    q = []
    types = {s["type"] for s in sigs}
    if "moratorium_extended" in types or "moratorium_enacted" in types:
        q.append("What is the study scope that ends the moratorium, and can a pre-application be filed during it?")
    if "water_constraint" in types:
        q.append("Which water source serves the site, and is a closed-loop or dry-cooling design a condition of approval?")
    if "opposition" in types:
        q.append("How many speakers are registered, and which concerns recur (traffic, water, noise)?")
    if "noise_limit" in types:
        q.append("Does the noise study measure at the property line the ordinance names?")
    if "queue_delay" in types:
        q.append("Is the interconnection study already requested, and what is the utility's current queue position?")
    if "hearing_scheduled" in types:
        q.append("What conditions did staff recommend, and has the applicant accepted them in writing?")
    if not q:
        q.append("No open issues on record; confirm the zoning classification and submittal checklist with staff.")
    timeline = sorted(({"date": s["date"], "summary": s["summary"], "doc": s["doc"], "signal": s["id"]} for s in sigs),
                      key=lambda t: t["date"])
    return {"jur": jur, "name": r["name"], "project": project, "project_label": corpus.PROJECT_TYPES[project],
            "score": r["score"], "band": r["band"], "months": r["months"], "parts": r["parts"],
            "timeline": timeline, "milestones": r["milestones"], "questions": q,
            "sources": sorted({s["doc"] for s in sigs})}
