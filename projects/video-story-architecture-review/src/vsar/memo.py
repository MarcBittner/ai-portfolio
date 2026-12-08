"""Advisor memo assembled from the computed advice. The model may phrase the summary; numbers are checked."""

import re

from vsar import gateway

SYSTEM = (
    "You write a 3-sentence advisor summary of an architecture review for a non-technical founder. "
    "Use ONLY the facts provided. Do not add any number that is not in the facts. "
    "Name the biggest risk first. Plain prose, no markdown."
)


def _nums(s: str) -> set[str]:
    return {x.rstrip(".,") for x in re.findall(r"\$?\d[\d,.]*", s)}


def _rows(advice: dict, open_items: list[dict]) -> list[dict]:
    cost, priv, ag, net = advice["cost"], advice["privacy"], advice["agency"], advice["network"]
    build = []
    for r in cost.get("rows", []):
        cite = r["cites"][0] if r.get("cites") else {}
        text = f"{r['component']}: {r['recommendation']}. {r.get('note', '')}"
        if r.get("condition"):
            text += f" Condition: {r['condition']}."
        build.append({"kind": "fact", "text": text, "doc": cite.get("doc"), "page": cite.get("page")})
    privacy = [{"kind": "open" if i["status"] != "pass" else "fact",
                "text": f"{i['law']} - {i['question']} {i['status'].upper()}: {i['why']}." + (f" Ask: {i['ask']}" if i["ask"] else ""),
                "doc": (i["cites"][0]["doc"] if i["cites"] else None), "page": (i["cites"][0]["page"] if i["cites"] else None)}
               for i in priv["items"]]
    agency = [{"kind": "fact", "text": f"Score {ag['score']} of {ag['of']} known points ({ag['pct']}%): {ag['verdict']}."}]
    agency += [{"kind": "open", "text": f"Negotiation ask: {a}"} for a in ag["asks"]]
    network = [{"kind": "open" if net["status"] == "gap" else "fact", "text": net["why"]},
               {"kind": "open" if net["remote_update"].startswith("not") else "fact",
                "text": f"Remote monitoring and updates: {net['remote_update']}."}]
    opens = [{"kind": "open", "text": f"{q['label']}: {q['status']}. {q['reason']}"} for q in open_items]
    return [{"name": n, "rows": r} for n, r in (("Build vs buy", build), ("Privacy (COPPA / FERPA)", privacy),
                                                ("Agency proposal", agency), ("Edge network", network),
                                                ("Open questions for the founder", opens)) if r]


def build(advice: dict, project: str, open_items: list[dict], use_model: bool = False, visitor: str = "") -> dict:
    sections = _rows(advice, open_items)
    gaps = sum(i["status"] == "gap" for i in advice["privacy"]["items"])
    high = [f for f in advice["findings"] if f["severity"] == "high"]
    summary = (f"{len(high)} high-severity findings: {gaps} privacy gaps, an agency proposal that scores "
               f"{advice['agency']['pct']}% ({advice['agency']['verdict']}), and "
               f"{'an uplink shortfall at the venue' if advice['network']['status'] == 'gap' else 'no network gap'}. "
               f"{len(open_items)} questions are open for the founder and none was filled with an assumed value.")
    label = {"source": "template", "note": "offline template"}
    if use_model:
        facts = "\n".join(f"- {f['area']}: {f['text'][:140]}" for f in advice["findings"][:4])
        try:
            r = gateway.chat(SYSTEM, f"Project: {project}\nFacts:\n{facts}", visitor, 90, timeout=58)
            extra = _nums(r["text"]) - _nums(facts)
            if extra:
                label = {"source": "template", "note": f"model summary rejected: numbers not in the facts ({', '.join(sorted(extra))})"}
            else:
                summary = " ".join(r["text"].split())
                label = {"source": "model", "note": f"{r['label']} ({r['tier']}); numbers checked against the facts"}
        except gateway.GatewayError as e:
            label = {"source": "template", "note": f"model unavailable: {e}"}
    return {"project": project, "summary": summary, "summary_label": label, "sections": sections,
            "open_items": len(open_items), "signoff": "Draft by agent. An advisor must review every open item before it goes to the founder."}
