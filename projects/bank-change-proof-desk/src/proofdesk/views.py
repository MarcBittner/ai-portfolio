import json
import uuid
from functools import wraps

from django.conf import settings
from django.core.exceptions import RequestDataTooBig
from django.db import OperationalError, connection
from django.http import HttpResponse, JsonResponse
from django.middleware.csrf import get_token
from django.views.decorators.csrf import csrf_exempt

from . import desk as actions
from . import rules, sample
from .accounts import masked, parts
from .models import Desk
from .sheet import SheetError, parse

COOKIE = "desk"


def error(message, status):
    return JsonResponse({"error": message}, status=status)


def csrf_failure(request, reason=""):
    return error("The page is out of date. Reload it and try again.", 403)


def api(*methods):
    def outer(view):
        @wraps(view)
        def inner(request, *args, **kwargs):
            if request.method not in methods:
                return error("This address does not answer to that.", 405)
            try:
                body = {}
                if request.method == "POST" and request.body:
                    body = json.loads(request.body)
                    if not isinstance(body, dict):
                        raise ValueError
                response = view(request, body, *args, **kwargs)
            except (actions.Refused, SheetError) as e:
                response = error(str(e), getattr(e, "status", 422))
            except RequestDataTooBig:
                response = error("That is more than 64 KB. Send less.", 413)
            except (ValueError, RecursionError):
                response = error("The request could not be read.", 400)
            except OperationalError:
                response = error("The database does not answer right now. Nothing was changed. Try again in a moment.", 424)
            response["Cache-Control"] = "private, no-store"
            return response
        return inner
    return outer


def find_desk(request):
    try:
        return Desk.objects.filter(id=uuid.UUID(request.COOKIES.get(COOKIE, ""))).first()
    except ValueError:
        return None


def my_desk(request):
    found = find_desk(request)
    if found is None:
        raise actions.Refused("Your copy of the desk was cleared. The sample cases are loaded again.", 409)
    return found


def show(case, assume=()):
    state = actions.judge(case, assume)
    channels, checks, shared = actions.facts(case)
    labels = {c.key: c.label for c in channels}
    return {
        "id": case.id, "payee": case.payee, "amount": case.amount, "story": case.story, "account": masked(case.account),
        "signers": case.signers, "version": case.version, "scripted": actions.scripted(case),
        "pay": {"new": parts(case.account), "old": parts(case.old_account) if case.old_account else None}, "shared": bool(shared),
        "status": state.status, "reason": state.reason, "takeovers": state.takeovers, "controlled": state.controlled,
        "channels": [
            {"key": c.key, "label": c.label, "fixed": c.fixed, "set_by": labels.get(c.set_by), "set_days_ago": c.set_days_ago,
             "recent": bool(c.set_by) and c.set_days_ago <= rules.RECENT_DAYS}
            for c in channels
        ],
        "checks": [
            {"kind": c.kind, "channel": labels[c.channel], "result": c.result, "speaker": c.speaker, "detail": c.detail,
             "note": state.notes[i], "counts": rules.counts_for(checks[i], case.account), "fallen": i in state.fallen}
            for i, c in enumerate(case.checks.all())
        ],
        "next": [vars(o) | {"label": labels[o.channel]} for o in rules.next_checks(channels, checks, case.account, shared)] if state.status == "hold" else [],
        "link": None if case.link_used else f"/payee/{case.link_token}",
        "events": [{"at": e.at.isoformat(), "text": e.text} for e in case.events.all()[:20]],
    }


@api("GET")
def health(request, body):
    with connection.cursor() as cursor:
        cursor.execute("select 1")
    return JsonResponse({"status": "ok"})


@api("GET")
def desk_view(request, body):
    desk = find_desk(request) or actions.open_desk()
    get_token(request)
    response = JsonResponse({
        "cases": [show(c) for c in desk.cases.prefetch_related("channels", "checks", "events")],
        "api_key": desk.api_key, "own": sample.OWN, "recent_days": rules.RECENT_DAYS,
    })
    response.set_cookie(COOKIE, str(desk.id), httponly=True, samesite="Lax", secure=request.is_secure(), max_age=86400)
    return response


@api("GET")
def case_view(request, body, case_id):
    case = my_desk(request).cases.filter(id=case_id).first()
    if case is None:
        raise actions.Refused("This case is no longer on the desk.", 404)
    return JsonResponse(show(case, request.GET.get("assume", "").split(",")))


@api("POST")
def check(request, body, case_id):
    return JsonResponse(show(actions.ask(my_desk(request), case_id, body.get("version"), body.get("kind"), str(body.get("channel")), body.get("answer"))))


@api("POST")
def link(request, body, case_id):
    return JsonResponse(show(actions.send_link(my_desk(request), case_id, body.get("version"))))


@api("POST")
def own_case(request, body):
    case = actions.add_case(my_desk(request), parse(str(body.get("text") or "")))
    return JsonResponse(show(case), status=201)


@api("POST")
def reset(request, body):
    actions.fill(my_desk(request))
    return JsonResponse({"ok": True})


@api("GET", "POST")
def payee(request, body, token):
    if request.method == "POST":
        actions.payee_submits(token, body.get("routing"), body.get("number"), body.get("name"))
        return JsonResponse({"ok": True})
    case = actions.by_link(token)
    get_token(request)
    # Nothing here helps a thief: no old account, no signer names, no hint of the checks that follow.
    return JsonResponse({"payee": case.payee})


@api("POST")
def release(request, body):
    return JsonResponse(actions.release(my_desk(request), body.get("case"), body.get("routing"), body.get("number")))


@csrf_exempt
@api("POST")
def release_api(request, body):
    kind, _, key = request.headers.get("Authorization", "").partition(" ")
    desk = Desk.objects.filter(api_key=key).first() if kind == "Bearer" and key.isascii() and "\0" not in key else None
    if desk is None:
        return error("Send the desk's key as Authorization: Bearer.", 401)
    return JsonResponse(actions.release(desk, body.get("case"), body.get("routing"), body.get("number")))


def not_found(request, exception=None):
    return HttpResponse(
        '<!doctype html><html lang="en"><meta name="viewport" content="width=device-width"><title>Not found</title>'
        '<p>There is no page at this address. <a href="/">Open the desk</a></p></html>', status=404)


def page(request, **kwargs):
    index = settings.WEB_DIST / "index.html"
    if not index.is_file():
        return HttpResponse("The page is not built. Run npm run build in web/.", status=424, content_type="text/plain")
    response = HttpResponse(index.read_bytes())
    response["Cache-Control"] = "no-cache"
    response["Referrer-Policy"] = "no-referrer"
    return response
