"""What a visitor can do to a case. Each change locks the case first, so two people cannot both act on an old view."""

from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from . import rules, sample
from .accounts import AccountError, masked, normalise
from .models import Case, Channel, Check, Desk, Event, new_token

MOST_DESKS = 300
MOST_CASES = 12
MOST_CHECKS = 60


class Refused(Exception):
    def __init__(self, message, status=422):
        super().__init__(message)
        self.status = status


def open_desk() -> Desk:
    Desk.objects.filter(created__lt=timezone.now() - timedelta(hours=24)).delete()
    old = Desk.objects.order_by("-created").values_list("id", flat=True)[MOST_DESKS - 1:]
    Desk.objects.filter(id__in=list(old)).delete()
    desk = Desk.objects.create()
    fill(desk)
    return desk


@transaction.atomic
def fill(desk: Desk) -> None:
    Desk.objects.select_for_update().get(id=desk.id)
    desk.cases.all().delete()
    for data in sample.CASES:
        add_case(desk, data)


@transaction.atomic
def add_case(desk: Desk, data: dict) -> Case:
    if desk.cases.count() >= MOST_CASES:
        raise Refused(f"This desk holds {MOST_CASES} cases. Press Reset sample data to clear it.")
    case = Case.objects.create(
        desk=desk, payee=data["payee"], amount=data["amount"], story=data.get("story", "Your own case."),
        account=data["account"], old_account=data.get("old_account", ""), signers=data["signers"],
        script={**data["script"], "account": data["account"]} if data.get("script") else {},
        link_channel=next((c[0] for c in data["channels"] if not c[4]), ""),
    )
    Channel.objects.bulk_create(
        Channel(case=case, key=k, label=label, set_by=by, set_days_ago=days, fixed=fixed) for k, label, by, days, fixed in data["channels"]
    )
    Check.objects.bulk_create(
        Check(case=case, kind=kind, channel=ch, result=result, speaker=who, detail=detail, account=case.account)
        for kind, ch, result, who, detail in data["checks"]
    )
    log(case, f"Case opened with {len(data['checks'])} answers on file.")
    return case


def log(case, text):
    Event.objects.create(case=case, text=text)


def facts(case: Case):
    channels = [rules.Channel(c.key, c.label, c.set_by or None, c.set_days_ago, c.fixed) for c in case.channels.all()]
    signers = {" ".join(s.lower().split()) for s in case.signers}
    checks = [
        rules.Check(c.kind, c.channel, c.result, c.account, c.speaker, " ".join(c.speaker.lower().split()) in signers)
        for c in case.checks.all()
    ]
    others = Case.objects.filter(desk=case.desk_id, account=case.account).exclude(id=case.id).values_list("payee", flat=True)
    shared = sorted({p for p in others if rules.compare_names(p, case.payee) != "full"})
    return channels, checks, shared


def scripted(case: Case) -> bool:
    """The written answers were given about one account. For another one the visitor enters the answer."""
    return case.script.get("account") == case.account


def judge(case: Case, assume=()) -> rules.Assessment:
    channels, checks, shared = facts(case)
    return rules.assess(channels, checks, case.account, shared, assume)


def _locked(desk: Desk, case_id, version) -> Case:
    case = Case.objects.select_for_update().filter(desk=desk, id=case_id).first()
    if case is None:
        raise Refused("This case is no longer on the desk. Press Reset sample data.", 404)
    if version != case.version:
        raise Refused("This case changed while you were looking at it. It is shown as it stands now. Look again, then decide.", 409)
    return case


def _step(case: Case):
    case.version += 1
    case.save()


@transaction.atomic
def ask(desk, case_id, version, kind, channel_key, answer=None) -> Case:
    """Runs a check. Sample cases answer from their script; for a visitor's own case the answer is passed in."""
    case = _locked(desk, case_id, version)
    channel = case.channels.filter(key=channel_key).first()
    if channel is None or kind != ("name" if channel.fixed else "confirmation"):
        raise Refused("This check is not possible on that channel.")
    if case.checks.count() >= MOST_CHECKS:
        raise Refused(f"A case holds at most {MOST_CHECKS} answers.")
    lines = case.script.get(f"{kind}:{channel_key}") if scripted(case) else None
    if lines:
        asked = case.checks.filter(kind=kind, channel=channel_key).exclude(result="timeout").count()
        answer = lines[min(asked, len(lines) - 1)]
    elif not isinstance(answer, dict):
        raise Refused("Enter what the other side answered.")
    if kind == "name":
        bank_name = str(answer.get("bank_name") or "").strip()[:120].replace("\0", "")
        if not bank_name:
            raise Refused("Enter the account holder's name as the bank returned it.")
        result, who, detail = rules.compare_names(case.payee, bank_name), "", f"The bank returned: {bank_name}"
    else:
        result, who = str(answer.get("result") or ""), str(answer.get("speaker") or "").strip()[:80].replace("\0", "")
        detail = str(answer.get("detail") or "")
        if result not in ("confirmed", "denied", "no answer"):
            raise Refused("The answer is confirmed, denied or no answer.")
        if result != "no answer" and not who:
            raise Refused("Enter who answered.")
    Check.objects.create(case=case, kind=kind, channel=channel_key, result=result, speaker=who, detail=detail, account=case.account)
    log(case, f"{channel.label}: {result}{f' by {who}' if who else ''}.")
    _step(case)
    return case


@transaction.atomic
def send_link(desk, case_id, version) -> Case:
    case = _locked(desk, case_id, version)
    if not case.link_channel:
        raise Refused("This case has no mailbox or phone to send a link to.")
    case.link_token, case.link_used = new_token(), False
    log(case, "New payee link made. The one before it stopped working.")
    _step(case)
    return case


def by_link(token) -> Case:
    case = Case.objects.filter(link_token=token).first()
    if case is None:
        raise Refused("This link is not valid. Ask the company that pays you for a new one.", 404)
    if case.link_used:
        raise Refused("This link was already used. Ask the company that pays you for a new one.", 409)
    return case


@transaction.atomic
def payee_submits(token, routing, number, speaker) -> None:
    Case.objects.select_for_update().filter(link_token=token).first()
    case = by_link(token)
    speaker = str(speaker or "").strip()[:80].replace("\0", "")
    if not speaker:
        raise Refused("Enter your full name.")
    try:
        account = normalise(routing, number)
    except AccountError as e:
        raise Refused(str(e)) from None
    changed = account != case.account
    if changed:
        case.old_account, case.account = case.account, account
    case.link_used = True
    Check.objects.create(
        case=case, kind="confirmation", channel=case.link_channel, result="confirmed", speaker=speaker, account=account,
        detail="Filled in the payee form through the link.",
    )
    log(case, f"Payee form sent in: {masked(account)}." + (" The account changed, so earlier answers no longer count." if changed else ""))
    _step(case)


@transaction.atomic
def release(desk, case_id, routing, number) -> dict:
    """The last question before money moves: may this exact account be paid on this case, as it stands now?"""
    case = Case.objects.select_for_update().filter(desk=desk, id=case_id).first() if str(case_id).isdecimal() and int(case_id) < 2**63 else None
    if case is None:
        raise Refused("There is no such case on this desk.", 404)
    try:
        account = normalise(routing, number)
    except AccountError as e:
        raise Refused(str(e)) from None
    state = judge(case)
    if account == case.account:
        ok, reason = state.status == "verified", state.reason
    elif account == case.old_account:
        ok, reason = False, "This is the account from before the change. It is not the one on this case."
    else:
        ok, reason = False, f"This is not the account on the case. The case is about {masked(case.account)}."
    log(case, f"Payment asked for {masked(account)}: {'release' if ok else 'hold'}.")
    return {"release": ok, "reason": reason, "case": case.id, "payee": case.payee, "account": masked(account)}
