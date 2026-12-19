"""Draft a DAP progress note from a de-identified transcript. The model sees tokens; real values are restored here afterwards."""
from __future__ import annotations

import json
import re

from . import llm, phi

SYSTEM = ("You draft a DAP progress note for a licensed therapist from a de-identified session transcript. "
          "Tokens such as [CLIENT_1] or [PERSON_2] stand for people and details; keep them exactly as written. "
          "Return only JSON with the keys data, assessment, plan. Each value is plain text of at most 80 words. "
          "Do not add a diagnosis, a procedure code, a billing remark, an age, a gender or any fact that is not in the transcript.")

SYMPTOM = re.compile(r"\b(anxi|panic|worr|sleep|appetite|sad|hopeless|worthless|heavy|grief|tight|racing|crash|lost|forget|memory|useless|pain|debt)\w*", re.I)
SKILL = re.compile(r"\b(thought record|breathing|exposure|behavioral activation|grounding|safety plan|graded|homework|routine|schedule|exercise|log|letter|walk)\w*", re.I)
RISK = re.compile(r"\b(pills|kill|suicid|hurt(ing)? myself|harm(ing)? myself|die|want it to stop|hopeless)\b", re.I)


def split_turns(text: str) -> list[tuple[str, str]]:
    out = []
    for ln in text.splitlines():
        m = re.match(r"^([^:]{1,40}):\s*(.+)$", ln)
        if m:
            out.append((m.group(1).strip(), m.group(2).strip()))
    return out


THEMES = [("sleep disturbance", r"sleep|insomnia"), ("worry and anxiety", r"worr|anxi|tight"), ("panic symptoms", r"panic|racing|numb"),
          ("grief", r"grief|died|memorial|anniversary"), ("low mood", r"hopeless|worthless|useless|heavy|sad|crash"),
          ("appetite change", r"appetite"), ("financial or relationship stress", r"debt|wants out|manager|launch"), ("memory concerns", r"memory|forget")]
PLAN_RX = re.compile(r"homework|plan for|between sessions|next (?:week|session)|want to see you|routine|structure|\bsafety plan\b|we(?:'ll| will) (?:build|keep|plan)", re.I)


def sentences(lines: list[str]) -> list[str]:
    return [s.strip() for ln in lines for s in re.split(r"(?<=[.!?])\s+", ln) if s.strip()]


def clip(text: str, n: int = 230) -> str:
    return text if len(text) <= n else text[:n].rsplit(" ", 1)[0] + "..."


def rules_note(redacted: str) -> dict:
    turns = split_turns(redacted)
    therapist = turns[0][0] if turns else ""
    client_lines = [t for who, t in turns if who.startswith("[CLIENT")]
    ther_lines = [t for who, t in turns if who == therapist]
    data = [s for s in client_lines if SYMPTOM.search(s)][:3] or client_lines[:2]
    ther = [s for s in sentences(ther_lines) if "?" not in s and not re.search(r"\[(PHONE|EMAIL)_", s)]
    plan_lines = [s for s in ther if PLAN_RX.search(s)][-2:]
    skills = [s for s in ther if SKILL.search(s) and s not in plan_lines][:2]
    risk = any(RISK.search(s) for s in client_lines)
    blob = " ".join(client_lines)
    themes = [name for name, rx in THEMES if re.search(rx, blob, re.I)][:4]
    d = "Client reported: " + clip(" ".join(data), 420)
    if skills:
        d += " Interventions used: " + clip(" ".join(skills), 300)
    a = ("Presenting themes: " + (", ".join(themes) if themes else "none identified from the transcript") + ". Client engaged and gave a coherent account of the week."
         + (" Risk language appears in the transcript; the clinician must complete a risk assessment before signing." if risk else " No risk language in the transcript."))
    p = clip(" ".join(plan_lines), 400) or "Continue weekly sessions and the strategies discussed."
    return {"data": d, "assessment": a, "plan": p, "risk": risk}


def validate(obj, tokens: set[str], atoms: list[str], source: str = "") -> tuple[dict | None, str]:
    if not isinstance(obj, dict) or not all(isinstance(obj.get(k), str) and obj[k].strip() for k in ("data", "assessment", "plan")):
        return None, "model output was not the expected data/assessment/plan JSON"
    text = " ".join(obj[k] for k in ("data", "assessment", "plan"))
    unknown = set(re.findall(r"\[[A-Z_]+_\d+\]", text)) - tokens
    if unknown:
        return None, f"model invented tokens {sorted(unknown)}"
    leaked = [a for a in atoms if a and re.search(rf"(?<!\w){re.escape(a)}(?!\w)", text, re.I)]
    if leaked:
        return None, "model output contained an identifier that was never sent to it"
    if re.search(r"\b9\d{4}\b", text):
        return None, "model output contained a procedure code"
    src = source.lower()
    strip = re.compile(r"\[[A-Z_]+_\d+\]")
    if set(re.findall(r"\d+", strip.sub("", text))) - set(re.findall(r"\d+", strip.sub("", src))):
        return None, "model output stated a number that is not in the transcript"
    if set(re.findall(r"\b(?:female|male|woman|man|girl|boy)\b", text.lower())) - set(re.findall(r"\b(?:female|male|woman|man|girl|boy)\b", src)):
        return None, "model output stated a gender that is not in the transcript"
    return {k: obj[k].strip() for k in ("data", "assessment", "plan")}, ""


def sensitive_atoms(roster: dict, mapping: dict[str, str]) -> list[str]:
    c = roster.get("client", {})
    atoms = [c.get("first", ""), c.get("last", ""), *c.get("nick", []), *roster.get("people", []), *roster.get("orgs", []),
             *roster.get("places", []), *roster.get("clinicians", []), *mapping.values()]
    return [a for a in atoms if a]


def compose(parts: dict) -> str:
    return f"DATA: {parts['data']}\nASSESSMENT: {parts['assessment']}\nPLAN: {parts['plan']}"


def draft(transcript: str, roster: dict, use_model: bool) -> dict:
    red = phi.redact(transcript, roster)
    atoms = sensitive_atoms(roster, red.mapping)
    sent = red.text
    remaining = phi.leaks(sent, red.mapping)
    assert not remaining, "redaction left an identifier in the text"
    rules = rules_note(sent)
    source, note_parts, prompt_sent, why = "rules", rules, None, ""
    if use_model and llm.enabled():
        prompt_sent = sent
        raw = llm.chat(SYSTEM, sent)
        if raw is None:
            why = "no model answered in time, the rule drafter wrote it"
        else:
            m = re.search(r"\{.*\}", raw, re.S)
            try:
                obj = json.loads(m.group(0)) if m else None
            except ValueError:
                obj = None
            ok, reason = validate(obj, set(red.mapping), atoms, sent)
            if ok:
                source, note_parts = "model", {**ok, "risk": rules["risk"]}
            else:
                why = f"model output rejected ({reason}); the rule drafter wrote it"
    elif use_model:
        why = "no model gateway configured here, the rule drafter wrote it"
    body = phi.restore(compose(note_parts), red.mapping)
    return {"redacted": sent, "counts": red.counts(), "mapping": red.mapping, "body": body, "source": source, "why": why,
            "risk": bool(note_parts.get("risk")), "model_prompt": prompt_sent,
            "raw_segments": phi.segments(transcript, red.alias)}
