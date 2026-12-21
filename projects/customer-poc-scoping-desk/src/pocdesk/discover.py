"""Rule-based discovery: pull the facts a solutions architect needs out of call notes, each with the sentence it came from.

Anything the notes do not state becomes an open question for the next call. Nothing is guessed.
"""

from __future__ import annotations

import re

SOURCE_LANGS = {"matlab": r"\bmatlab\b", "ada": r"\bada\b", "fortran": r"\bfortran\b", "c": r"\b(?:hand-tuned |legacy )?c library\b|\bc code\b",
                "c++": r"\bc\+\+"}
TARGETS = {"embedded GPU": r"\bjetson\b|\bembedded gpu\b|\bcuda\b", "ARM": r"\barm\b|\bcortex\b", "FPGA": r"\bfpga\b",
           "DSP": r"\bnew dsp\b"}
ENVIRONMENTS = {"air-gapped": r"air-gapped|air gapped", "classified enclave": r"classified", "on-prem": r"on-prem"}

NEEDS = [
    ("mission", "What is the mission or business problem, in the customer's words?"),
    ("source", "Which language and which components hold the code that has to change?"),
    ("target", "What hardware does the result have to run on?"),
    ("environment", "Where does the work run: air-gapped, on-prem or a connected cloud?"),
    ("verification", "What must be proven about the new code, and who accepts that proof?"),
    ("timeline", "What date or review is the proof of concept working towards?"),
    ("success", "What measurable result would make the customer say the proof of concept worked?"),
    ("decision", "Who decides, and which criteria will they weigh?"),
]

CRITERIA = {
    "verifiability": (r"equivalen|bit-exact|proof|prove|verif|tolerance", "Proof the new code behaves like the old"),
    "performance": (r"speedup|latency|real-time|faster|throughput", "Speed on the target hardware"),
    "schedule": (r"weeks|timeline|deadline|flight test|schedule", "Time to a working demonstration"),
    "deployability": (r"air-gapped|on-prem|classified|hosted", "Runs inside the customer's environment"),
    "certification": (r"do-178|certif|misra|traceab", "Evidence a certifying authority accepts"),
    "cost": (r"\bcost\b|quote|budget|price", "Cost to the customer"),
}


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]


def _first(text: str, pattern: str) -> str | None:
    for s in sentences(text):
        if re.search(pattern, s, re.I):
            return s
    return None


def _pick(text: str, table: dict[str, str]) -> tuple[str, str] | None:
    for name, pat in table.items():
        q = _first(text, pat)
        if q:
            return name, q
    return None


def extract(text: str) -> dict:
    low = text.lower()
    facts: dict[str, dict] = {}
    src = _pick(text, SOURCE_LANGS)
    if src:
        facts["source"] = {"value": src[0], "quote": src[1]}
    tgt = _pick(text, TARGETS)
    if tgt:
        facts["target"] = {"value": tgt[0], "quote": tgt[1]}
    envs = [(n, q) for n, p in ENVIRONMENTS.items() if (q := _first(text, p))]
    if envs:
        facts["environment"] = {"value": " + ".join(n for n, _ in envs), "quote": envs[0][1]}
    ver = _first(text, r"bit-exact|equivalen|proof|prove|do-178|misra|verification evidence")
    if ver:
        kinds = [k for k, p in (("bit-exact", r"bit-exact"), ("tolerance", r"tolerance"), ("equivalence proof", r"equivalen|proof|prove"),
                                ("certification evidence", r"do-178|misra|certif")) if re.search(p, low)]
        facts["verification"] = {"value": ", ".join(kinds), "quote": ver}
    m = re.search(r"(\d+)\s*weeks", low)
    if m:
        facts["timeline"] = {"value": int(m.group(1)), "quote": _first(text, r"\d+\s*weeks") or ""}
    sp = re.search(r"(\d+)\s*x\s+speedup", low)
    if sp:
        facts["success"] = {"value": f"{sp.group(1)}x speedup", "quote": _first(text, r"speedup") or ""}
    mission = _first(text, r"\bmission\b|\bneed to\b|want it|must move|have to (?:change|move)|upgraded")
    if mission:
        facts["mission"] = {"value": "stated", "quote": mission}
    rt = re.search(r"(\d+)\s*ms", low)
    constraints = []
    if "hard real-time" in low and rt:
        constraints.append({"kind": "hard real-time", "value": f"{rt.group(1)} ms", "quote": _first(text, r"real-time") or ""})
    if "air-gapped" in low or "air gapped" in low or "classified" in low:
        constraints.append({"kind": "no hosted services", "value": "required", "quote": facts["environment"]["quote"]})
    if re.search(r"certification is mandatory|must\b.*(?:misra|do-178)|do-178", low):
        constraints.append({"kind": "certification evidence", "value": "required", "quote": _first(text, r"do-178|certif|misra") or ""})
    if re.search(r"bit-exact", low):
        constraints.append({"kind": "numerical fidelity", "value": "bit-exact or documented tolerance", "quote": _first(text, r"bit-exact") or ""})
    if re.search(r"support the effort|can support|engineers", low):
        eng = re.search(r"(two|three|four|one|\d+)\s+of their engineers", low)
        if eng:
            constraints.append({"kind": "customer engineers available", "value": eng.group(1), "quote": _first(text, r"engineers") or ""})
    decision = _first(text, r"decide|program office|care most|prefer|chief engineer said")
    if decision:
        facts["decision"] = {"value": "stated", "quote": decision}
    return {"facts": facts, "constraints": constraints}


def weights(text: str) -> list[dict]:
    """Weight 1 to 5 per criterion: one point for being named at all, one per extra sentence that names it, two when the customer says they care most or prefer it."""
    out = []
    sents = sentences(text)
    for key, (pat, label) in CRITERIA.items():
        hits = [s for s in sents if re.search(pat, s, re.I)]
        w = 1 + min(len(hits), 2) if hits else 1
        emphasised = [s for s in hits if re.search(r"care most|prefer|must|mandatory|hard", s, re.I)]
        if emphasised:
            w += 2
        out.append({"key": key, "label": label, "weight": min(w, 5), "quote": (emphasised or hits or [""])[0], "stated": bool(hits)})
    return out


def open_questions(facts: dict) -> list[dict]:
    return [{"field": f, "question": q, "owner": "Solutions Architect"} for f, q in NEEDS if f not in facts]


def discover(text: str) -> dict:
    e = extract(text)
    return {"facts": e["facts"], "constraints": e["constraints"], "weights": weights(text), "open_questions": open_questions(e["facts"]),
            "coverage": {"found": len(e["facts"]), "needed": len(NEEDS)}}
