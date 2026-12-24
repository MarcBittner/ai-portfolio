"""Three roles: one proposes claims, one reviews them, and code checks both before the optimizer listens."""

import json
import math
from dataclasses import asdict, dataclass

from . import llm
from .known import Known

MAX_CLAIMS = 3
SUPPORTED, REFUTED = 1.5, -1.5  # differences in standard errors


@dataclass
class Claim:
    """Good runs have this setting between low and high."""

    factor: str
    low: float
    high: float
    why: str
    cites: list[str]
    by: str
    verdict: str = "open"
    code: str = ""
    reason: str = ""

    @property
    def key(self) -> str:
        return f"{self.factor}:{self.low:g}:{self.high:g}"


def _sides(known: Known, c: Claim) -> tuple[list[float], list[float]]:
    at = known.factors.index(c.factor)
    inside, outside = [], []
    for r in known.measured:
        if r.result is not None:
            (inside if c.low <= r.settings[at] <= c.high else outside).append(r.result)
    return inside, outside


def evidence(known: Known, c: Claim) -> dict | None:
    """How the team's own results inside the range compare with those outside. None: too few to say."""
    a, b = _sides(known, c)
    if len(a) < 4 or len(b) < 4:
        return None
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    va, vb = (sum((v - m) ** 2 for v in s) / (len(s) - 1) for s, m in ((a, ma), (b, mb)))
    error = math.sqrt(va / len(a) + vb / len(b))
    return {"inside": round(ma, 2), "outside": round(mb, 2), "n_inside": len(a), "n_outside": len(b),
            "t": (ma - mb) / error if error else math.copysign(99, ma - mb) if ma != mb else 0.0}


def check(known: Known, c: Claim) -> Claim:
    """The rules no agent can talk its way around. Sets the verdict to drop, or leaves it open."""
    def drop(code: str, reason: str) -> Claim:
        c.verdict, c.code, c.reason = "drop", code, reason
        return c

    if c.factor not in known.factors:
        return drop("NO_SUCH_SETTING", f"The campaign has no setting “{c.factor[:40]}”.")
    if not (math.isfinite(c.low) and math.isfinite(c.high)) or c.low > c.high:
        return drop("BAD_RANGE", "The range is empty.")
    if not c.cites:
        return drop("NO_EVIDENCE", "The claim names no run and no paper.")
    runs, notes, late = {r.id for r in known.measured}, {n.id for n in known.notes}, {n.id for n in known.withheld}
    for cite in c.cites:
        if cite in late:
            return drop("FROM_THE_FUTURE", f"{cite} was published after the day of this decision.")
        if cite not in runs and cite not in notes:
            return drop("NOT_KNOWN_YET", f"{cite} is not measured yet at this point of the replay, so nobody could know it.")
    at = known.factors.index(c.factor)
    inside = sum(c.low <= s[at] <= c.high for s in known.candidates)
    if not inside:
        return drop("NOTHING_THERE", "No run that is still open lies in this range.")
    if inside > 0.8 * len(known.candidates):
        return drop("SAYS_NOTHING", f"{inside} of {len(known.candidates)} open runs lie in this range, so it does not help to choose.")
    e = evidence(known, c)
    if e and e["t"] < REFUTED:
        return drop("AGAINST_OUR_DATA", f"Our own {e['n_inside']} runs in this range average {e['inside']}, the other {e['n_outside']} average {e['outside']}.")
    return c


def propose_by_rule(known: Known, dropped: set[str]) -> list[Claim]:
    """Read each note as a claim, and look for the setting that the best runs so far have in common."""
    claims = [Claim(n.factor, n.low, n.high, n.text, [n.id], "note") for n in sorted(known.notes, key=lambda n: n.published, reverse=True)]
    good = sorted((r for r in known.measured if known.objective.allows(r)), key=lambda r: (-r.result, r.settings))
    if len(good) >= 8:
        top = good[:4]
        for at, factor in enumerate(known.factors):
            low, high = min(r.settings[at] for r in top), max(r.settings[at] for r in top)
            c = Claim(factor, low, high, "The four best runs so far have this in common.", [r.id for r in top], "runs")
            e = evidence(known, c)
            if e and e["t"] > SUPPORTED and check(known, c).verdict == "open":
                claims.append(c)
    fresh = [c for c in claims if c.key not in dropped]
    # Settled claims come first, then notes that nobody has tested here, the newest first.
    return sorted(fresh, key=lambda c: -(e["t"] if (e := evidence(known, c)) else 1.0))[:MAX_CLAIMS + 1]


def review_by_rule(known: Known, c: Claim) -> Claim:
    e = evidence(known, c)
    c.verdict = "keep"
    if e is None:
        c.code, c.reason = "UNTESTED", "Too few of our own runs to judge it. It steers the choice until they say otherwise."
    elif e["t"] >= SUPPORTED:
        c.code, c.reason = "SUPPORTED", f"Our own {e['n_inside']} runs in this range average {e['inside']}, the other {e['n_outside']} average {e['outside']}."
    else:
        c.code, c.reason = "UNDECIDED", f"Our own runs do not settle it yet: {e['inside']} in this range, {e['outside']} outside."
    return c


PROPOSER = """You plan experiments for a solar cell lab. You see the objective, the runs measured so far and notes from papers.
Name at most 3 claims of the form: good runs have setting F between LOW and HIGH. Each claim must cite the ids of runs or notes you were given.
Papers often used another cell than ours, so trust our own runs more. Do not repeat a dropped claim.
Answer only with JSON: {"claims":[{"factor":"...","low":0,"high":0,"why":"one short sentence","cites":["id"]}]}"""
REVIEWER = """You review claims that will steer the next runs in a solar cell lab. Try to find what is wrong with each one:
confounded settings, too few runs, a paper about another cell. Answer only with JSON:
{"reviews":[{"claim":1,"verdict":"keep or drop","reason":"one short sentence"}]} with one entry for each claim."""


def _table(known: Known) -> str:
    head = ",".join(["id", *known.factors, "result", *(["kept"] if known.objective.kept is not None else [])])
    rows = [",".join([r.id, *(f"{s:g}" for s in r.settings), "failed" if r.result is None else f"{r.result:g}",
                      *([] if known.objective.kept is None else ["" if r.kept is None else f"{r.kept:g}"])]) for r in known.measured]
    return "\n".join([head, *rows])


def briefing(known: Known, dropped: set[str]) -> str:
    """All that a model is told. Runs that are not measured are left out, and so is how many there are."""
    goal = f"result at least {known.objective.target:g}" + (f" and kept at least {known.objective.kept:g}" if known.objective.kept is not None else "")
    notes = "\n".join(f"{n.id} ({n.published}): {n.text} [{n.factor} {n.low:g} to {n.high:g}]" for n in known.notes) or "none"
    ranges = ", ".join(f"{f} {lo:g} to {hi:g}" for f, (lo, hi) in zip(known.factors, known.ranges, strict=True))
    return f"Objective: {goal}\nSettings: {ranges}\nNotes:\n{notes}\nRuns:\n{_table(known)}\nDropped claims: {', '.join(sorted(dropped)) or 'none'}"


def _json(text: str) -> dict:
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("no JSON")
    out = json.loads(text[start:end + 1])
    if not isinstance(out, dict):
        raise TypeError("no object")
    return out


def _read_claims(text: str) -> list[Claim]:
    out = []
    for c in _json(text)["claims"][:MAX_CLAIMS]:
        cites = [str(x)[:30] for x in c["cites"]][:12]
        out.append(Claim(str(c["factor"])[:40], float(c["low"]), float(c["high"]), str(c["why"])[:240], cites, "model"))
    return out


def decide(known: Known, dropped: set[str], idea: Claim | None, use_model: bool, visitor: str = "") -> tuple[list[Claim], dict]:
    """Proposal, check and review. Returns all claims with their verdicts, and who did which part."""
    who = {"proposer": "rules", "reviewer": "rules", "model": "", "trouble": ""}
    claims = None
    if use_model and llm.address():
        answer = llm.ask(PROPOSER, briefing(known, dropped), visitor)
        try:
            claims = [c for c in _read_claims(answer.text) if c.key not in dropped]
            who["proposer"], who["model"] = "model", answer.model
        except (ValueError, KeyError, TypeError, AttributeError):
            who["trouble"] = answer.trouble or "The model's proposal could not be read."
    if claims is None:
        claims = propose_by_rule(known, dropped)
    claims = ([idea] if idea else []) + claims
    for c in claims:
        check(known, c)
    alive = [c for c in claims if c.verdict == "open"]
    if alive and who["proposer"] == "model":
        listing = "\n".join(f"{i}. {c.factor} between {c.low:g} and {c.high:g}. {c.why} Cites {', '.join(c.cites)}." for i, c in enumerate(alive, 1))
        answer = llm.ask(REVIEWER, briefing(known, dropped) + "\nClaims:\n" + listing, visitor)
        try:
            for r in _json(answer.text)["reviews"]:
                n = int(r["claim"])
                if 1 <= n <= len(alive) and str(r["verdict"]).lower().startswith("drop"):
                    alive[n - 1].verdict, alive[n - 1].code = "drop", "REVIEWER"
                    alive[n - 1].reason = str(r["reason"])[:240]
            who["reviewer"] = "model"
        except (ValueError, KeyError, TypeError, AttributeError):
            who["trouble"] = answer.trouble or "The model's review could not be read."
    steering: set[str] = set()
    for c in alive:
        if c.verdict != "open":
            continue
        if c.factor in steering:
            c.verdict, c.code, c.reason = "wait", "SAME_SETTING", "A stronger claim about the same setting steers already."
            continue
        if len(steering) == MAX_CLAIMS:
            c.verdict, c.code, c.reason = "wait", "ENOUGH", "Three claims steer at a time. This one waits."
            continue
        review_by_rule(known, c)
        steering.add(c.factor)
    return claims, who


def as_dict(c: Claim) -> dict:
    return {**asdict(c), "key": c.key}
