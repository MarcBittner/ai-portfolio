"""The prompt: its placeholders, the plain writer that stands in for a model, and the check on every reply."""
import re

from .rules import iso, show, when

STATUS = {"done": "done", "on_time": "on time", "late": "late", "cannot_confirm": "cannot confirm"}

LIVE = """You answer customers who ask how their order is going.
Order: {{order_title}}
Runs bought: {{runs_bought}}
Runs done: {{runs_in_history}}
Promised by: {{promised_by}}
The customer asks: {{customer_question}}
Say if the order is done, on time or late, and how many runs are done."""

PLACEHOLDERS = {
    "order_title": "What was bought",
    "runs_bought": "How many runs the customer paid for",
    "promised_by": "The date the customer was given",
    "customer_question": "The customer's own words",
    "runs_in_history": "Every completed row in the last good pull. It does not look at raid, character, date or proof",
    "pro_log_count": "What the pro typed in",
    "runs_that_count": "Only rows that meet the terms of the order",
    "finish_estimate": "When the booked hours finish the missing runs, with weekly resets and loot limits",
    "pull_state": "How fresh the pull is, and whether the count may be higher",
    "next_reset": "The next weekly reset of the game",
}
SLOT = re.compile(r"\{\{\s*([^{}]*?)\s*\}\}")
MAX_TEMPLATE = 4000


class BadTemplate(ValueError):
    pass


def names_in(template: str) -> list[str]:
    if not template.strip():
        raise BadTemplate("The prompt is empty.")
    if len(template) > MAX_TEMPLATE:
        raise BadTemplate(f"The prompt has {len(template)} characters. The limit is {MAX_TEMPLATE}.")
    names = SLOT.findall(template)
    unknown = sorted({n for n in names if n not in PLACEHOLDERS})
    if unknown:
        raise BadTemplate(f"No such placeholder: {', '.join(n[:40] or 'empty braces' for n in unknown[:5])}.")
    return names


def pull_text(facts) -> str:
    pull = facts["pull"]
    seen = f"last good pull {show(when(pull['seen_at']))}" if pull["seen_at"] else "no good pull yet"
    refused = {"private": "the customer's activity history is private", "maintenance": "the game API is down",
               "throttled": "the game API is limiting our calls", "refused": "the game API refused the call"}
    text = f"{refused[pull['error']]}; {seen}" if pull["error"] else seen
    if facts["why_open"] and facts["status"] != "done":
        text += f"; the count may be higher, because {' and '.join(facts['why_open'])}"
    if facts["status"] == "cannot_confirm":
        text += "; do not call the order on time or late"
    return text


def values_for(order, facts) -> dict:
    finish = facts["finish"] and when(facts["finish"])
    texts = {
        "order_title": order["title"], "runs_bought": facts["target"], "promised_by": show(when(facts["promised"])),
        "customer_question": order["question"], "runs_in_history": facts["raw"], "pro_log_count": order["pro_log"],
        "runs_that_count": facts["count"],
        "finish_estimate": ("already done" if facts["status"] == "done" else show(finish) if finish
                            else "the booked hours do not cover the missing runs"),
        "pull_state": pull_text(facts),
        "next_reset": show(when(facts["next_reset"])) if facts["next_reset"] else "this game has none",
    }
    return {"text": {k: str(v) for k, v in texts.items()}, "facts": facts, "order": order}


def render(template: str, values: dict) -> str:
    names_in(template)
    return SLOT.sub(lambda m: values["text"][m[1]], template)


def write(template: str, values: dict) -> tuple[str, str]:
    """A reply by fixed rules. It may use a value only if the prompt has its placeholder."""
    has, facts, order = set(names_in(template)), values["facts"], values["order"]
    title = f"{order['title']}: " if "order_title" in has else ""
    count = (facts["count"] if "runs_that_count" in has else facts["raw"] if "runs_in_history" in has
             else order["pro_log"] if "pro_log_count" in has else None)
    if count is None or "runs_bought" not in has:
        return "cannot_confirm", f"{title}I cannot see how many of your runs are done."
    target = facts["target"]
    if count >= target:
        return "done", f"{title}all done. {target} of {target} counted."
    so_far = f"{title}{count} of {target} done so far."
    if "pull_state" in has and facts["status"] == "cannot_confirm":
        seen = facts["pull"]["seen_at"]
        since = f"That count is from {show(when(seen))}" if seen else "I have not seen your runs yet"
        ask = {"private": "Your activity history is private, so I cannot see newer runs. Please open it in your "
                          "privacy settings and I will check again."}.get(
            facts["pull"]["error"], "I cannot see newer runs yet. I will check again before I give you a time.")
        return "cannot_confirm", f"{so_far} {since}. {ask}"
    promised = values["text"]["promised_by"] if "promised_by" in has else None
    if "finish_estimate" in has:
        finish = facts["finish"] and when(facts["finish"])
        if finish and finish <= when(facts["promised"]):
            return "on_time", f"{so_far} Your pro is booked to finish by {show(finish)}."
        if promised:
            return "late", (f"{so_far} I am sorry, this will not make {promised}. "
                            + (f"The booked hours finish it by {show(finish)}." if finish
                               else "The booked hours do not cover the runs that are left."))
    return "on_time", f"{so_far} You are on track" + (f" for {promised}." if promised else ".")


WORDS = {w: str(n) for n, w in enumerate(
    ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"])}
NOT_A_CLAIM = re.compile(r"\b(not|cannot|no|never|will|should|until|once|when|before|after|if|by|to|almost|nearly)\b|n't")
DONE = re.compile(r"\b(order|it|it's|that's|everything|run|clear|you|you're|is|all|now)\b[^.!?;]{0,25}"
                  r"\b(done|complete|completed|finished|wrapped up)\b")
ON_TIME = re.compile(r"\b(on time|on track|in time|on schedule)\b")
LATE = re.compile(r"\b(late|delayed|behind schedule|overdue)\b")
SAYS = {"done": "It says the order is done.", "on_time": "It says it is on time.", "late": "It says it is late.",
        "cannot_confirm": "It says nobody can tell."}


def truth_line(facts) -> str:
    count = f"{facts['count']} of {facts['target']} count"
    promised = show(when(facts["promised"]))
    if facts["status"] == "done":
        return f"The order is done: {count}."
    if facts["status"] == "on_time":
        return f"{count}, and the booked hours finish it by {show(when(facts['finish']))}. Promised: {promised}."
    if facts["status"] == "late":
        end = f"finish it by {show(when(facts['finish']))}" if facts["finish"] else "do not cover the rest"
        return f"{count}, and the booked hours {end}. Promised: {promised}."
    return f"{count} for sure, but the count may be higher, because {' and '.join(facts['why_open'])}."


def check(status: str, reply: str, facts: dict) -> list[str]:
    """Problems in a reply, from a model or from the plain writer. An empty list means it may go out."""
    truth, count, target = facts["status"], facts["count"], facts["target"]
    problems = []
    if status != truth:
        said = "The order is done and the reply does not say so." if truth == "done" else SAYS[status]
        problems.append(said if truth == "done" else f"{said} {truth_line(facts)}")
    low = reply.lower().replace("\u2019", "'")
    low = re.sub(r"\b(" + "|".join(WORDS) + r")\b", lambda m: WORDS[m[1]], low)
    for a, b in re.findall(r"\b(\d+)\s*(?:of|out of|/)\s*(?:the |your )?(\d+)\b", low):
        if (int(a), int(b)) != (count, target):
            problems.append(f"It says {a} of {b}. The pull supports {count} of {target}.")
    for a in re.findall(r"\b(\d+)\s+(?:\w+\s+){0,2}(?:left|to go|remaining)\b", low):
        if int(a) != target - count:
            problems.append(f"It says {a} left. The pull supports {target - count} left.")
    for clause in re.split(r"[.!?;]\s|\bbut\b", low):
        plain = not NOT_A_CLAIM.search(clause) and not re.search(r"\d+\s*(?:of|out of|/)\s*\d+", clause)
        if truth != "done" and status != "done" and plain and DONE.search(clause):
            problems.append("Its words call the order done.")
        no = re.search(r"\b(not|cannot|no|never)\b|n't", clause)
        if truth in ("late", "cannot_confirm") and status == truth and ON_TIME.search(clause) and not no:
            problems.append("Its words call the order on time.")
        if truth in ("done", "on_time") and status == truth and LATE.search(clause) and not no:
            problems.append("Its words call the order late.")
    pull = facts["pull"]
    known = [when(t) for t in (facts["promised"], facts["finish"], facts["next_reset"], facts["now"],
                               pull["seen_at"], pull["tried_at"]) if t]
    for day in sorted(set(re.findall(r"\b(mon|tue|wed|thu|fri|sat|sun)(?:day|sday|nesday|rsday|urday)?\b", low))):
        if day not in {show(t)[:3].lower() for t in known}:
            problems.append(f"It names a {day.title()}, and no date of this order is on that day.")
    for clock in sorted(set(re.findall(r"\b\d{1,2}:\d\d\b", low))):
        if clock.zfill(5) not in {iso(t)[11:16] for t in known}:
            problems.append(f"It names {clock}, and no time of this order matches.")
    return list(dict.fromkeys(problems))
