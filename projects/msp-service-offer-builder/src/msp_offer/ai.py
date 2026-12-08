"""Model calls. The model only phrases facts that code already produced; the review gate
checks its output and a template is used when the gate or the gateway fails."""
from __future__ import annotations

from . import llm, offer, review

SYS = ("You write short service descriptions for a managed backup service sold by a service provider. "
       "Use only the facts given. 3 sentences. No promises or guarantees.")


def _template(o: dict) -> str:
    s, p = o["sla"], o["pricing"]
    return (f"The {o['offer_tier']} tier backs up your data at least every {s['rpo_h']} hours and restores within "
            f"{s['rto_h']} hours of a declared incident. Backups are kept for {s['retention_d']} days and restores are "
            f"tested every {s['restore_test_days']} days. It is priced at ${p['price_per_tb']:,.2f} per TB per month.")


def narrative(o: dict, visitor: str) -> dict:
    s, p = o["sla"], o["pricing"]
    facts = (f"Tier {o['offer_tier']}. Backup at least every {s['rpo_h']} hours. Restore within {s['rto_h']} hours. "
             f"Retention {s['retention_d']} days. Restore test every {s['restore_test_days']} days. "
             f"Immutable: {'yes' if s['immutable'] else 'no'}. Price {p['price_per_tb']:.2f} dollars per TB per month.")
    out = llm.chat(SYS, facts, _template(o), visitor, max_tokens=110)
    gate = review.check(out["text"], offer.allowed_numbers(o), facts)
    if not gate["passed"]:
        return {"text": _template(o), "tier": "offline", "label": "template: model draft was blocked by the review gate",
                "gate": gate, "blocked_draft": out["text"]}
    return {**out, "gate": gate}


def roadmap_note(rec: dict, partner: dict, visitor: str) -> dict:
    fallback = (f"{rec['title']}: {rec['summary']} It closes your open gap ({', '.join(rec['closes']).replace('_', ' ')}) "
                f"and applies to your {partner['customers']} customers.")
    sysm = "You write one short sentence telling a partner account team why a new feature matters to them. Use only the facts given."
    prompt = f"Feature: {rec['title']}. {rec['summary']} Closes: {', '.join(rec['closes'])}. Partner has {partner['customers']} customers."
    out = llm.chat(sysm, prompt, fallback, visitor, max_tokens=60)
    gate = review.check(out["text"], {float(partner["customers"])}, prompt)
    if not gate["passed"]:
        return {"text": fallback, "tier": "offline", "label": "template: model draft was blocked by the review gate", "gate": gate}
    return {**out, "gate": gate}
