"""The policy, written once and compiled to both answer set programming and Z3."""

from dataclasses import dataclass

from .data import CD_SPEC, PARTICLE_LIMIT, QUEUE_LIMIT_HOURS

# name -> (plain text, ASP body over variable L)
CONDITIONS = {
    "cd_out": ("critical dimension is out of spec", "cd_out(L)"),
    "cd_ok": ("critical dimension was measured and is in spec", "cd_ok(L)"),
    "dirty": (f"more than {PARTICLE_LIMIT} particles", f"particles(L,P), P > {PARTICLE_LIMIT}"),
    "queued": (
        f"waited more than {QUEUE_LIMIT_HOURS} hours after etch",
        f"queue_hours(L,Q), Q > {QUEUE_LIMIT_HOURS}",
    ),
    "engineering": ("is an engineering lot", "isa(L,engineering)"),
    "high_reliability": ("is a high reliability lot", "isa(L,high_reliability)"),
    "excursion": ("ran in a chamber that is in excursion", "chamber(L,C), excursion(C)"),
}


@dataclass(frozen=True)
class Rule:
    id: str
    effect: str
    when: tuple[str, ...]
    title: str


RULES = (
    Rule("R1", "hold", ("cd_out",), "Hold out-of-spec lots"),
    Rule("R2", "hold", ("dirty",), "Hold lots with too many particles"),
    Rule("R3", "waive", ("engineering", "cd_ok"), "Exception: engineering lots may carry particles"),
    Rule("R4", "hold", ("high_reliability", "excursion"), "Hold high reliability lots on excursion"),
    Rule("R5", "rework", ("queued",), "Re-clean lots that waited too long"),
)

# (winner, loser): the winner defeats the loser when both apply.
PRIORITIES = (("R3", "R2"), ("R1", "R5"), ("R2", "R5"))

# Choices an engineer may add to settle a conflict.
OPTIONAL = (("R4", "R5"), ("R5", "R4"))


def priorities(added: list[tuple[str, str]]) -> list[tuple[str, str]]:
    chosen = [tuple(p) for p in added]
    if any(p not in OPTIONAL for p in chosen):
        raise ValueError("unknown priority")
    if ("R4", "R5") in chosen and ("R5", "R4") in chosen:
        raise ValueError("R4 and R5 cannot both win")
    return list(PRIORITIES) + chosen


def describe() -> list[dict]:
    return [
        {
            "id": r.id,
            "effect": r.effect,
            "title": r.title,
            "when": [CONDITIONS[c][0] for c in r.when],
        }
        for r in RULES
    ]


def program(order: list[tuple[str, str]]) -> str:
    lo, hi = CD_SPEC
    lines = [
        "isa(L,C) :- grade(L,C).",
        "isa(L,P) :- isa(L,C), subclass(C,P).",
        f"cd_out(L) :- cd(L,V), V < {lo}.",
        f"cd_out(L) :- cd(L,V), V > {hi}.",
        "cd_ok(L) :- cd(L,_), not cd_out(L).",
        # Open world for measurements: absent is unknown, never a pass.
        "measured(L) :- cd(L,_).",
        "unknown(L,cd) :- grade(L,_), not measured(L).",
    ]
    for r in RULES:
        body = ", ".join(CONDITIONS[c][1] for c in r.when)
        lines.append(f"applies({r.id.lower()},L) :- grade(L,_), {body}.")
    lines += [f"overrides({a.lower()},{b.lower()})." for a, b in order]
    lines += [
        "defeated(R,L,W) :- applies(R,L), applies(W,L), overrides(W,R), not beaten(W,L).",
        "beaten(R,L) :- defeated(R,L,_).",
        "stands(R,L) :- applies(R,L), not beaten(R,L).",
        "#show isa/2. #show applies/2. #show defeated/3. #show stands/2. #show unknown/2.",
    ]
    return "\n".join(lines)
