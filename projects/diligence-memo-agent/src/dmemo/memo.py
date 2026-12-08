"""IC memo assembled from verified claims only."""

import re

from dmemo import gateway

SECTION_ORDER = ["Site control", "Interconnection", "Offtake", "Permits", "Title"]
SYSTEM = (
    "You write a 3-sentence executive summary of a solar project's diligence status for an investment "
    "committee. Use ONLY the facts provided. Do not add any number that is not in the facts. "
    "Mention open items. Plain prose, no markdown."
)


def _nums(s: str) -> set[str]:
    return {x.rstrip(".,") for x in re.findall(r"\$?\d[\d,.]*", s)}


def template_summary(claims: list[dict]) -> str:
    found = [c for c in claims if c["status"] in ("found", "approved", "corrected")]
    open_ = [c for c in claims if c["status"] in ("review", "not_found")]
    return (f"{len(found)} of {len(claims)} diligence terms are established with a cited source page; "
            f"{len(open_)} are open and routed to an expert reviewer "
            f"({', '.join(c['label'].lower() for c in open_) or 'none'}). "
            "No open item has been filled with an assumed value.")


def build(claims: list[dict], project: str, use_model: bool = False, visitor: str = "") -> dict:
    sections = []
    for name in SECTION_ORDER:
        rows = []
        for c in [x for x in claims if x["section"] == name]:
            if c["status"] in ("found", "approved", "corrected"):
                cite = f"{c.get('doc_title', c.get('doc', ''))} p.{c['page']}" if c.get("page") else "reviewer"
                tag = " (reviewer-corrected)" if c["status"] == "corrected" else ""
                rows.append({"kind": "fact", "text": f"{c['label']}: {c['value']}{tag}", "cite": cite,
                             "doc": c.get("doc"), "page": c.get("page"), "term": c["term"]})
            elif c["status"] == "confirmed_absent":
                rows.append({"kind": "absent", "text": f"{c['label']}: confirmed absent from the bundle", "term": c["term"]})
            else:
                rows.append({"kind": "open", "text": f"{c['label']}: NOT FOUND - routed to expert. {c.get('reason', '')}",
                             "term": c["term"]})
        sections.append({"name": name, "rows": rows})
    summary, label = template_summary(claims), {"source": "template", "note": "offline template"}
    if use_model:
        facts = "\n".join(f"- {r['text']}" for s in sections for r in s["rows"])
        try:
            r = gateway.chat(SYSTEM, f"Project: {project}\nFacts:\n{facts}", visitor, 220)
            extra = _nums(r["text"]) - _nums(facts)
            if extra:
                label = {"source": "template", "note": f"model summary rejected: numbers not in the facts ({', '.join(sorted(extra))})"}
            else:
                summary = " ".join(r["text"].split())
                label = {"source": "model", "note": f"{r['label']} ({r['tier']}); numbers checked against the facts"}
        except gateway.GatewayError as e:
            label = {"source": "template", "note": f"model unavailable: {e}"}
    return {"project": project, "summary": summary, "summary_label": label, "sections": sections,
            "open_items": sum(1 for s in sections for r in s["rows"] if r["kind"] == "open"),
            "signoff": "Draft by agent. Not signed: an expert must clear every open item and sign."}
