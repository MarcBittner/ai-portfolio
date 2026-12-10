"""What the model is asked for, and the code that decides whether its answer is usable."""
import re

from imgauthz import gate, pulls, threats

COMMENT_SYSTEM = ("You are a security engineer commenting on a pull request that failed an authorization test. "
                  "Write 3 short plain sentences to the developer: what an attacker can now do, why the code allows it, and what to change. Use only the facts given.")
DESIGN_SYSTEM = "You threat model API designs. Answer with only the ids from the list that apply, comma separated."


def facts(pr: str) -> str:
    failed = [t for t in gate.run(pr)["tests"] if not t["passed"]]
    lines = "\n".join(f"- {t['route']}: {t['why']}" for t in failed[:4])
    return f"Pull request: {pulls.PULLS[pr]['title']}\nFailed checks:\n{lines}\nDiff:\n{gate.diff(pr)[:900]}"


def failed_routes(pr: str) -> list:
    return sorted({t["route"] for t in gate.run(pr)["tests"] if not t["passed"]})


def template_comment(pr: str) -> str:
    failed = [t for t in gate.run(pr)["tests"] if not t["passed"]]
    why = " ".join(dict.fromkeys(t["why"].rstrip(".") + "." for t in failed))
    return f"The authorization gate failed on {', '.join(failed_routes(pr))}. {why} Please restore the check so the listed requests are refused, then rerun the gate."


def check_comment(pr: str, text: str) -> str:
    """Why a model draft is not usable, or an empty string."""
    low = text.lower()
    if not any(r in low or r.replace("_", " ") in low for r in failed_routes(pr)):
        return "does not name the route that failed"
    for claim in ("safe to merge", "no security risk", "looks good", "can be merged", "fully secure"):
        if claim in low:
            return f"contradicts the failed build (“{claim}”)"
    if re.search(r"\bcve-\d", low):
        return "cites a CVE that the test never produced"
    return ""


def keyword_threats(design: str) -> list:
    words = set(re.findall(r"[a-z]+", design.lower()))
    return [k for k, (_, hints) in threats.CATALOG.items() if words & set(hints)]


def parse_threats(answer: str) -> list:
    return [k for k in threats.CATALOG if re.search(rf"(?<![a-z-]){re.escape(k)}(?![a-z-])", answer.lower())]
