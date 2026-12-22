from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone

from . import rules
from .models import CheckIn, LessonDone, Patient, SleepNight

# Groups smaller than this are withheld from partner reports so no one can be picked out.
MIN_CELL = 5


def today():
    return timezone.now().date()


def patient(patient_id: int) -> Patient:
    found = Patient.objects.filter(pk=patient_id).first()
    if not found:
        raise rules.Rejected("No such patient.")
    return found


def advice(p: Patient) -> rules.Advice:
    since = today() - timedelta(days=6)
    nights = [(n.minutes_in_bed, n.minutes_asleep) for n in p.nights.all() if n.date >= since]
    return rules.window_advice(nights, p.window_minutes)


def _replayed(model, p: Patient, key: str) -> bool:
    existing = model.objects.filter(client_key=key).first()
    if existing and existing.patient_id != p.pk:
        raise rules.Rejected("This request key belongs to another record.")
    return existing is not None


def _save_once(model, p: Patient, key: str, lookup: dict, values: dict) -> bool:
    """Returns True when the same request was already saved, so a retry changes nothing."""
    if not 8 <= len(key) <= 64:
        raise rules.Rejected("Missing request key.")
    if _replayed(model, p, key):
        return True
    try:
        with transaction.atomic():
            model.objects.update_or_create(patient=p, **lookup, defaults={**values, "client_key": key})
    except IntegrityError:
        if _replayed(model, p, key):
            return True
        raise
    return False


def log_night(patient_id: int, minutes_in_bed: int, minutes_asleep: int, key: str) -> bool:
    rules.check_night(minutes_in_bed, minutes_asleep)
    p = patient(patient_id)
    values = {"minutes_in_bed": minutes_in_bed, "minutes_asleep": minutes_asleep}
    return _save_once(SleepNight, p, key, {"date": today()}, values)


def _advance(p: Patient) -> None:
    done = p.lessons.filter(week=p.week).exists() and p.check_ins.filter(week=p.week).exists()
    if done and p.week < rules.WEEKS:
        p.window_minutes = advice(p).window_minutes
        p.week += 1
        p.save(update_fields=["week", "window_minutes"])


@transaction.atomic
def submit_check_in(patient_id: int, week: int, isi: list[int], mood: list[int], key: str) -> bool:
    values = {"isi_answers": isi, "isi_score": rules.isi_score(isi), "mood_score": rules.mood_score(mood)}
    p = Patient.objects.select_for_update().filter(pk=patient_id).first()
    if not p:
        raise rules.Rejected("No such patient.")
    if _replayed(CheckIn, p, key):
        return True
    if week != p.week:
        raise rules.Rejected(f"This check-in is for week {week}, but the program is on week {p.week}. Reload.")
    duplicate = _save_once(CheckIn, p, key, {"week": week}, values)
    _advance(p)
    return duplicate


@transaction.atomic
def complete_lesson(patient_id: int, week: int) -> None:
    p = Patient.objects.select_for_update().filter(pk=patient_id).first()
    if not p:
        raise rules.Rejected("No such patient.")
    if week != p.week:
        raise rules.Rejected(f"Week {week} is not the current week. Reload.")
    LessonDone.objects.get_or_create(patient=p, week=week)
    _advance(p)


def cohort() -> list[dict]:
    since = today() - timedelta(days=6)
    rows = []
    for p in Patient.objects.prefetch_related("check_ins", "nights").order_by("id"):
        scores = [c.isi_score for c in p.check_ins.all()]
        nights = sum(1 for n in p.nights.all() if n.date >= since)
        flags = []
        if any(c.mood_score >= rules.MOOD_FOLLOW_UP for c in list(p.check_ins.all())[-1:]):
            flags.append("Mood follow-up")
        if len(scores) >= 2 and scores[-1] - scores[0] >= 4:
            flags.append("Sleep worse")
        if nights <= 2:
            flags.append("Disengaging")
        rows.append(
            {
                "id": p.pk,
                "name": p.name,
                "sponsor": p.sponsor,
                "week": p.week,
                "baseline": scores[0] if scores else None,
                "latest": scores[-1] if scores else None,
                "status": rules.outcome(scores[0] if scores else None, scores[-1] if scores else None, len(scores)),
                "nights_logged": nights,
                "flags": flags,
            }
        )
    return rows


def partner_report() -> list[dict]:
    groups: dict[str, list[dict]] = {}
    for row in cohort():
        groups.setdefault(row["sponsor"], []).append(row)
    report = []
    for sponsor, rows in sorted(groups.items()):
        measured = [r for r in rows if r["status"] != "Too early"]
        line = {"sponsor": sponsor, "enrolled": len(rows), "measured": len(measured), "suppressed": False,
                "mean_change": None, "responder_percent": None, "remission_percent": None}
        if len(measured) < MIN_CELL:
            line["suppressed"] = True
        else:
            n = len(measured)
            line["mean_change"] = round(sum(r["latest"] - r["baseline"] for r in measured) / n, 1)
            line["responder_percent"] = round(
                100 * sum(r["baseline"] - r["latest"] >= rules.RESPONSE_DROP for r in measured) / n
            )
            line["remission_percent"] = round(100 * sum(r["status"] == "Remission" for r in measured) / n)
        report.append(line)
    return report
