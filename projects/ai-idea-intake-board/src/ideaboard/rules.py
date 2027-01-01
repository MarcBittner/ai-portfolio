"""One table of rules. Same form in, same answer out; no model is involved here."""
from collections.abc import Callable
from dataclasses import dataclass

FIELDS = {
    "work": ("How the work goes", {
        "fixed": "Same steps every time, can be written down",
        "lookup": "The answer is in written documents",
        "depends": "The next step depends on what was found",
        "unwritten": "Nobody has written down how to decide"}),
    "data": ("Data used", {
        "phi": "Patient names and diagnoses",
        "deid": "De-identified patient data (identifiers removed)",
        "staff": "Employee records",
        "business": "Internal documents or figures, no patient data",
        "public": "Published material only"}),
    "reader": ("Who reads the output", {
        "staff": "Our own staff", "member": "Patients or members", "system": "Another system"}),
    "action": ("Does it act by itself?", {
        "suggests": "No, it suggests and a person decides", "acts": "Yes, it acts by itself"}),
    "vendor": ("Where the data goes", {
        "inside": "Stays on our own systems",
        "covered": "Vendor with a business associate agreement",
        "uncovered": "Vendor without a business associate agreement"}),
    "frequency": ("How often", {"daily": "Every day", "weekly": "Every week", "monthly": "Every month or less"}),
    "source": ("Written source it needs", {
        "none": "None", "benefits": "benefit policy manual", "drugs": "drug coverage criteria",
        "handbook": "HR handbook", "finance": "finance procedures", "scheduling": "scheduling rules"}),
}

PATTERNS = {"plain": "Plain code", "search": "Search in documents", "agent": "Agent", "not_now": "Not now"}
PATTERN_MEANING = {
    "plain": "ordinary software that follows written steps; no AI model",
    "search": "a model answers from passages found in your own documents",
    "agent": "a model chooses its own next step, using the tools it is given",
    "not_now": "do not build it as described",
}
DATA_CLASSES = {"phi": "Patient data", "deid": "De-identified", "staff": "Employee data",
                "business": "Internal data", "public": "Public data"}

PRIVACY_502 = ("45 CFR 164.502(e)", "https://www.law.cornell.edu/cfr/text/45/164.502")
DEID_514 = ("45 CFR 164.514(b)", "https://www.law.cornell.edu/cfr/text/45/164.514")
SIMPLEST = ("Use the lowest level of complexity that works",
            "https://learn.microsoft.com/en-us/azure/architecture/ai-ml/guide/ai-agent-design-patterns")
AGENTS = ("Agents where the steps cannot be set in advance",
          "https://www.anthropic.com/engineering/building-effective-agents")


@dataclass(frozen=True)
class Rule:
    key: str
    kind: str  # pattern (first match wins), class, review or ready (every match counts)
    when: Callable[[dict, str], bool]
    gives: str
    because: str
    owner: str = ""
    source: tuple[str, str] | None = None


def built(pattern):
    return pattern != "not_now"


def model_used(pattern):
    return pattern in ("search", "agent")


RULES = (
    Rule("stop_vendor", "pattern", lambda f, p: f["data"] == "phi" and f["vendor"] == "uncovered", "not_now",
         "Patient data to a vendor without a business associate agreement", source=PRIVACY_502),
    Rule("unwritten", "pattern", lambda f, p: f["work"] == "unwritten", "not_now",
         "Nobody has written down how to decide, so there is nothing to code, search or test against"),
    Rule("fixed", "pattern", lambda f, p: f["work"] == "fixed", "plain",
         "The steps are fixed and known, so ordinary code does it", source=SIMPLEST),
    Rule("no_source", "pattern", lambda f, p: f["work"] == "lookup" and f["source"] == "none", "not_now",
         "The answer is said to be in documents, but no written source is named"),
    Rule("lookup", "pattern", lambda f, p: f["work"] == "lookup", "search",
         "The answer already stands in written sources", source=SIMPLEST),
    Rule("depends", "pattern", lambda f, p: f["work"] == "depends", "agent",
         "The next step depends on what the last one found", source=AGENTS),

    *(Rule(f"class_{d}", "class", lambda f, p, d=d: f["data"] == d, name, f"Data used: {FIELDS['data'][1][d]}")
      for d, name in DATA_CLASSES.items()),

    Rule("review_architecture", "review", lambda f, p: model_used(p), "Architecture review",
         "A model is part of it", "Enterprise architect"),
    Rule("review_code", "review", lambda f, p: p == "plain", "Code review",
         "Ordinary software, reviewed the usual way", "Engineering lead"),
    Rule("review_privacy", "review", lambda f, p: built(p) and f["data"] in ("phi", "staff"), "Privacy review",
         "It uses data about identified people", "Privacy officer"),
    Rule("review_deid", "review", lambda f, p: built(p) and f["data"] == "deid", "De-identification check",
         "Someone must confirm the identifiers are really removed", "Privacy officer", DEID_514),
    Rule("review_vendor", "review", lambda f, p: built(p) and f["vendor"] != "inside", "Vendor security review",
         "Data leaves our own systems", "Security lead"),
    Rule("review_baa", "review", lambda f, p: built(p) and f["data"] == "phi" and f["vendor"] == "covered",
         "Agreement scope check", "The vendor agreement must cover this use of patient data", "Privacy officer",
         PRIVACY_502),
    Rule("review_member", "review", lambda f, p: built(p) and f["reader"] == "member", "Member wording review",
         "Patients or members read the output", "Member communications lead"),
    Rule("review_autonomy", "review", lambda f, p: built(p) and f["action"] == "acts", "Sign-off to act alone",
         "It acts without a person deciding first", "Business owner"),

    Rule("ready_rule_tests", "ready", lambda f, p: p == "plain", "A test for every written rule",
         "plain code", "Delivery team"),
    Rule("ready_alerts", "ready", lambda f, p: p == "plain", "Monitoring: alert on a failed run",
         "plain code", "Operations"),
    Rule("ready_manual", "ready", lambda f, p: p == "plain", "Rollback: switch off and do the step by hand",
         "plain code", "Process owner"),
    Rule("ready_eval_questions", "ready", lambda f, p: p == "search",
         "Evaluation set: real questions with known answers", "search", "Requesting department"),
    Rule("ready_source_monitor", "ready", lambda f, p: p == "search",
         "Monitoring: unanswered and wrong-source answers", "search", "Operations"),
    Rule("ready_source_owner", "ready", lambda f, p: p == "search", "A named role keeps the documents current",
         "search", "Source owner"),
    Rule("ready_search_off", "ready", lambda f, p: p == "search",
         "Rollback: switch off and search the documents by hand", "search", "Process owner"),
    Rule("ready_eval_cases", "ready", lambda f, p: p == "agent",
         "Evaluation set: whole cases, including ones where it must stop", "agent", "Requesting department"),
    Rule("ready_step_log", "ready", lambda f, p: p == "agent", "Monitoring: every step and tool call is logged",
         "agent", "Operations"),
    Rule("ready_step_limit", "ready", lambda f, p: p == "agent", "A limit on steps per case and a stop switch",
         "agent", "Delivery team"),
    Rule("ready_undo", "ready", lambda f, p: p == "agent", "Rollback: every action can be undone",
         "agent", "Delivery team"),
    Rule("ready_person_decides", "ready", lambda f, p: model_used(p) and f["action"] == "suggests",
         "Human approval: a person decides on every suggestion", "suggests", "Process owner"),
    Rule("ready_approve_member", "ready", lambda f, p: built(p) and f["reader"] == "member",
         "Human approval: a person approves a message before a member sees it", "members read it", "Process owner"),
    Rule("ready_stop_undo", "ready", lambda f, p: built(p) and f["action"] == "acts",
         "Human approval: unclear cases go to a person, who can stop and undo", "acts alone", "Process owner"),
    Rule("ready_access_log", "ready", lambda f, p: built(p) and f["data"] == "phi",
         "Access log, and only the patient data the task needs", "patient data", "Privacy officer"),
)

ALLOWED_WAYS = (
    "Sign a business associate agreement with the vendor before any patient data is sent",
    "Run it on our own systems",
    "Send only data de-identified under 45 CFR 164.514(b)",
)

# Why each simpler choice falls short, shown with the choice that was made.
SIMPLER = {
    "plain": "Nothing simpler: this is the simplest choice.",
    "search": "Plain code is not enough: the answer is written in prose, not in fixed steps.",
    "agent": "Plain code is not enough: the steps are not known in advance. Search in documents is not enough: "
             "one lookup does not settle it, because the next step depends on what was found.",
}


def _entry(rule):
    return {"name": rule.gives, "because": rule.because, "owner": rule.owner, "source": rule.source}


def decide(form: dict) -> dict:
    first = next(r for r in RULES if r.kind == "pattern" and r.when(form, ""))
    pattern = first.gives
    matched = [r for r in RULES if r.kind != "pattern" and r.when(form, pattern)]
    stopped = None
    if first.key == "stop_vendor":
        stopped = {"reason": first.because, "allowed": list(ALLOWED_WAYS), "source": first.source}
    return {
        "pattern": pattern,
        "pattern_name": PATTERNS[pattern],
        "meaning": PATTERN_MEANING[pattern],
        "rule": first.because,
        "source": first.source,
        "simpler": SIMPLER.get(pattern, ""),
        "data_class": next(r.gives for r in matched if r.kind == "class"),
        "reviews": [_entry(r) for r in matched if r.kind == "review"],
        "readiness": [_entry(r) for r in matched if r.kind == "ready"],
        "stopped": stopped,
        "applied": [first.key] + [r.key for r in matched],
    }
