"""Gather what an investigator needs, then let the model word it. A summary that cites
an identifier or number missing from the evidence, or comes from the small backup
model, is thrown away."""
from __future__ import annotations

import re

from . import llm
from .core import System, clock, verify_chain


def gather(system: System) -> dict:
    if not system.alerts:
        return {"alert": None, "facts": []}
    alert = system.alerts[-1]
    st = system.stations[alert["station"]]
    rows = [e for e in st.log if e["n"] in alert["entries"]]
    facts = [alert["text"]]
    for gid in sorted({e["grant"] for e in rows}):
        g = system.grants[gid]
        facts.append(f"{gid} was {g['mode']} access, approved by {g['approved_by']}, "
                     f"ticket {g['ticket'] or 'none'}, expiry {clock(g['expires'])}")
        if gid in system.revocations:
            facts.append(f"{gid} was revoked at {clock(system.revocations[gid])}")
    facts += [f"entry {e['n']} at {clock(e['minute'])}: {e['who']} ran {e['detail'].split(':')[0]}"
              for e in rows]
    chain = verify_chain(st.log)
    facts.append(f"station log of {chain['entries']} entries, chain "
                 f"{'intact' if chain['ok'] else 'broken'}")
    return {"alert": alert, "facts": facts}


def grounded(text: str, facts: list[str]) -> bool:
    source = " ".join(facts).lower()
    cited = re.findall(r"\b(?:g|req|fw|wo|inc)-\d+\b|\d+", text.lower())
    return all(re.search(rf"(?<!\d){re.escape(c)}(?!\d)", source) for c in cited)


def summarise(system: System, use_model: bool, visitor: str = "") -> dict:
    ev = gather(system)
    if not ev["alert"]:
        return {**ev, "summary": None}
    template = (
        f"{ev['alert']['text']}. The station could not receive the revocation until its link "
        "returned. Next: confirm with the operations lead what the commands changed, restore "
        "the last known good configuration if needed, and shorten the grant lifetime for this "
        "station if its outages are usually shorter."
    )
    answer = {"text": template, "tier": "offline", "label": "deterministic template (model not asked)"}
    if use_model:
        answer = llm.chat(
            "Summarise a security event for an engineer in three short sentences. Use only the "
            "facts given. Do not add numbers or identifiers.",
            "\n".join(ev["facts"]), template, visitor, max_tokens=130,
        )
        why = None
        if answer["tier"] == "fallback":
            why = "only the small backup model was free, and it gets the order of events wrong"
        elif answer["tier"] != "offline" and not grounded(answer["text"], ev["facts"]):
            why = "model cited something not in the evidence"
        if why:
            answer = {"text": template, "tier": "offline", "label": f"deterministic template ({why})"}
    return {**ev, "summary": answer}
