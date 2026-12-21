import json
import re
import urllib.error
import urllib.request

from django.conf import settings
from django.db import transaction

from .models import AuditEntry, Fact, Lesson, Suggestion

_END = ".!?\n"


class Conflict(Exception):
    pass


def sentence_bounds(body: str, start: int, end: int) -> tuple[int, int]:
    lo = max(body.rfind(c, 0, start) for c in _END) + 1
    ends = [i for i in (body.find(c, end) for c in _END) if i != -1]
    hi = min(ends) + 1 if ends else len(body)
    while lo < start and body[lo] in " ":
        lo += 1
    return lo, hi


def find_drift(body: str, fact: Fact) -> list[dict]:
    out = []
    for m in re.finditer(fact.pattern, body):
        found = m.group(1)
        if found == fact.current_value:
            continue
        lo, hi = sentence_bounds(body, m.start(), m.end())
        before = body[lo:hi]
        g0 = m.start(1) - lo
        after = before[:g0] + fact.current_value + before[g0 + len(found):]
        out.append({"found": found, "before": before, "after": after})
    return out


def scan_all() -> dict:
    facts = list(Fact.objects.all())
    created = 0
    lessons = Lesson.objects.all()
    for lesson in lessons:
        for fact in facts:
            for d in find_drift(lesson.body, fact):
                s, was_new = Suggestion.objects.get_or_create(
                    lesson=lesson, fact=fact, status="pending", before=d["before"],
                    defaults={"found_value": d["found"], "new_value": fact.current_value,
                              "draft": d["after"]},
                )
                if not was_new and s.new_value != fact.current_value:
                    s.new_value, s.draft = fact.current_value, d["after"]
                    s.draft_source = Suggestion._meta.get_field("draft_source").default
                    s.draft_label = Suggestion._meta.get_field("draft_label").default
                    s.save()
                created += was_new
    return {"lessons_scanned": lessons.count(), "new_suggestions": created,
            "pending": Suggestion.objects.filter(status="pending").count()}


@transaction.atomic
def decide(sid: int, approve: bool) -> Suggestion:
    s = Suggestion.objects.select_related("lesson").get(pk=sid)
    if s.status != "pending":
        raise Conflict("already decided")
    if approve:
        if s.before not in s.lesson.body:
            raise Conflict("the lesson changed since this was drafted; rescan")
        s.lesson.body = s.lesson.body.replace(s.before, s.draft, 1)
        s.lesson.save()
    s.status = "approved" if approve else "rejected"
    s.save()
    AuditEntry.objects.create(suggestion=s, action=s.status, note=s.draft[:200])
    return s


SYSTEM = (
    "You edit corporate training text. Rewrite the sentence so it states the new value "
    "naturally. Keep it one sentence, keep the tone. Output only the sentence."
)


def gateway_chat(system: str, prompt: str, visitor: str = "") -> tuple[str, str, str]:
    req = urllib.request.Request(
        settings.LLM_GATEWAY_URL.rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                      {"role": "user", "content": prompt}],
                         "max_tokens": 80}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    with urllib.request.urlopen(req, timeout=25) as r:
        d = json.loads(r.read())
    return d["choices"][0]["message"]["content"], d.get("x_tier", ""), d.get("x_label", "")


def polish(sid: int, visitor: str = "", chat=gateway_chat) -> Suggestion:
    s = Suggestion.objects.get(pk=sid)
    if s.status != "pending":
        raise Conflict("already decided")
    prompt = f"Sentence: {s.before}\nOld value: {s.found_value}\nNew value: {s.new_value}"
    try:
        text, tier, label = chat(SYSTEM, prompt, visitor)
    except (urllib.error.URLError, TimeoutError, KeyError, ValueError, OSError):
        s.draft_label = "Model unavailable: keeping the rule-based edit"
        s.save()
        return s
    text = text.strip().strip('"')
    if s.new_value not in text or len(text) > 400 or "\n" in text:
        s.draft_label = "Model draft rejected (missing the new value): keeping the rule-based edit"
    else:
        s.draft = text
        s.draft_source = f"model:{tier or 'unknown'}"
        s.draft_label = (label or f"Drafted by a model ({tier})") + ". Check the wording before approving"
    s.save()
    return s
