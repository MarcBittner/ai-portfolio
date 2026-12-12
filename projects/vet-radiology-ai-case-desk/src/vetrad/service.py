"""Study workflow. Every read and write is scoped to one practice."""
from __future__ import annotations

from django.db import transaction

from vetrad import drafts
from vetrad.data import PRACTICES, STUDIES
from vetrad.models import AuditEvent, Practice, Study
from vetrad.resolver import FLAGS, resolve

MIN_REASON = 10


class Refused(Exception):
    def __init__(self, message: str, status: int = 422, problems: list[str] | None = None) -> None:
        super().__init__(message)
        self.message, self.status, self.problems = message, status, problems or []


@transaction.atomic
def seed(slug: str | None = None) -> None:
    for s, name in PRACTICES:
        if slug and s != slug:
            continue
        practice, _ = Practice.objects.get_or_create(slug=s, defaults={"name": name})
        practice.studies.all().delete()
        for row in STUDIES[s]:
            Study.objects.create(practice=practice, **row)


def get(slug: str, ref: str) -> Study:
    try:
        return Study.objects.select_related("practice").get(practice__slug=slug, ref=ref)
    except Study.DoesNotExist:
        raise Refused("no such study at this practice", 404) from None


def view(study: Study) -> dict:
    f = study.facts
    return {
        "ref": study.ref, "patient": study.patient, "study": study.study, "referring": study.referring,
        "flag": study.flag, "flag_text": FLAGS.get(study.flag, "Unknown"), "finding": f.get("finding", ""),
        "confidence": f.get("confidence"), "quality": f.get("quality"), "note": f.get("note", ""),
        "status": study.status, "outcome": study.outcome,
        "events": [{"actor": e.actor, "action": e.action, "detail": e.detail, "at": e.at.isoformat()}
                   for e in study.events.all()],
    }


def _for_draft(study: Study) -> dict:
    return {"ref": study.ref, "patient": study.patient, "study": study.study, "practice": study.practice.name,
            "flag": study.flag, "facts": study.facts}


def _fix(study: Study):
    return resolve(study.flag, study.facts)


def work(slug: str, ref: str, visitor: str = "") -> dict:
    study = get(slug, ref)
    fix = _fix(study)
    message = drafts.draft(_for_draft(study), fix, visitor)
    AuditEvent.objects.create(study=study, actor="agent", action="proposed",
                              detail=f"{fix.title} (draft: {message['source']})")
    return {"fix": fix.to_dict(), "draft": message, "study": view(study)}


def check_draft(slug: str, ref: str, text: str) -> list[str]:
    study = get(slug, ref)
    return drafts.check(text, _for_draft(study), _fix(study))


OUTCOMES = {
    "page_stat": (Study.WAITING, "Page sent to the on-call radiologist with the AI read attached; waiting for their report."),
    "page_with_caveat": (Study.WAITING, "Page sent with the AI's uncertainty stated; waiting for the radiologist."),
    "radiologist_first": (Study.WAITING, "Queued for a radiologist; the AI read stays hidden from the vet until they sign."),
    "withhold_ai": (Study.WAITING, "Queued for an unaided radiologist read; no AI read is shown."),
    "request_repeat_views": (Study.WAITING, "Repeat views requested from the technician; the AI read re-runs on the new images."),
    "publish_overlay": (Study.PUBLISHED, "Preliminary AI read published to the vet; queued for radiologist review."),
    "publish_normal": (Study.PUBLISHED, "Preliminary normal read published to the vet; radiologist report still follows."),
    "publish_with_caveat": (Study.PUBLISHED, "Published early with the uncertainty shown; queued for radiologist review."),
}


def approve(slug: str, ref: str, message: str, reason: str = "") -> dict:
    study = get(slug, ref)
    if study.status != Study.OPEN:
        raise Refused("this study was already actioned", 409)
    fix = _fix(study)
    if not fix.allowed:
        raise Refused("this study has no automated step")
    if fix.needs_reason and len(reason.strip()) < MIN_REASON:
        raise Refused(f"publishing early needs a written reason ({MIN_REASON}+ characters)")
    problems = drafts.check(message, _for_draft(study), fix)
    if problems:
        raise Refused("the message did not pass the check", problems=problems)

    status, outcome = OUTCOMES[fix.action]
    with transaction.atomic():
        moved = Study.objects.filter(pk=study.pk, status=Study.OPEN).update(status=status, outcome=outcome)
        if not moved:
            raise Refused("this study was already actioned", 409)
        detail = fix.title + (f". Reason: {reason.strip()}" if reason.strip() else "")
        AuditEvent.objects.create(study=study, actor="clinician", action="approved", detail=detail)
        AuditEvent.objects.create(study=study, actor="system", action=status, detail=outcome)
    return view(get(slug, ref))
