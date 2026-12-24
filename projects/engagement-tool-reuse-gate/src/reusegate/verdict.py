from dataclasses import dataclass

from .market import ENOUGH
from .scan import Finding, Scan
from .sheet import Client

LEAKS = ("name", "number", "derived", "source", "profile", "hint")


@dataclass
class Verdict:
    code: str
    title: str
    reason: str
    next: str
    open: int = 0


def kept(f: Finding, keep: dict[str, str]) -> bool:
    """Only a doubtful finding can be kept, and only with a reason."""
    return not f.sure and bool(keep.get(f.keep_key, "").strip())


def judge(s: Scan, client: Client, keep: dict[str, str], approval: str, text: str, read: bool) -> Verdict:
    leaks = [f for f in s.findings if f.kind in LEAKS and not kept(f, keep)]
    broken = [f for f in s.findings if f.kind in ("undeclared", "unused")]
    n = sum(f.kind in LEAKS and kept(f, keep) for f in s.findings)
    marks = f" {n} doubtful {'mark was' if n == 1 else 'marks were'} kept with a reason." if n else ""
    if not text.strip():
        return Verdict("empty", "Nothing to check", "The workflow is empty.", "Paste a workflow, or choose one.")
    if client.terms == "never":
        return Verdict("never", "Leave it in the project",
                       "The contract forbids reuse of work from this engagement. Cleaning the text changes nothing.",
                       "Take it off the list, or build the tool again from a source the firm owns.", len(leaks))
    if leaks:
        singles = [f for f in leaks if f.kind != "profile"]
        parts = []
        if singles:
            verb = "may lead" if not any(f.sure for f in singles) else "leads" if len(singles) == 1 else "lead"
            parts.append(f"{len(singles)} {'place' if len(singles) == 1 else 'places'} {verb} back to the client.")
        if len(singles) < len(leaks):
            who = "No company fits" if not s.fits else "Only 1 company fits" if s.fits == 1 else \
                f"Only {s.fits} companies fit"
            parts.append(f"{who} the description, even without a name. The rule here is at least {ENOUGH}.")
        return Verdict("blocked", "Do not share it yet", " ".join(parts), _advice(leaks), len(leaks))
    if broken:
        return Verdict("broken", "Clean, but it would not run",
                       f"{len(broken)} {'input is' if len(broken) == 1 else 'inputs are'} not declared or not used.",
                       "Fix the inputs, or the next team will guess.")
    if not read:
        return Verdict("look", "Clean so far. Take a second look",
                       f"No clear match with the sheet is left.{marks} "
                       "A hint that is on no list may still be in the text.",
                       "Ask AI for a second look at this text.")
    fit = f" The description fits {s.fits} companies." if s.fits else \
        " The description was not counted: it has no sector, region or ownership that this check knows."
    if client.terms == "ask" and not approval.strip():
        return Verdict("ask", "Clean. Now ask the client partner",
                       f"No clear match with the sheet is left.{marks}{fit} "
                       "The contract allows reuse only with approval.",
                       "Write down who approved it and when.")
    ok = f" Approved: {approval.strip()}." if client.terms == "ask" else " The contract allows reuse."
    return Verdict("ready", "Ready for the firm toolkit", f"No clear match with the sheet is left.{marks}{fit}{ok}",
                   "Fill it in for another client once before you publish it.")


def _advice(leaks: list[Finding]) -> str:
    kinds = {f.kind for f in leaks if f.sure}
    if kinds & {"name", "number", "derived"}:
        return "Replace names and figures with inputs."
    if "source" in kinds:
        return "Replace the copied words with an input. The next client has its own research."
    if "profile" in kinds:
        return "Widen the description until more companies fit."
    return "Look at what is marked. Reword it, or keep it and say why."
