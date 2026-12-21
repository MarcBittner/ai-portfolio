
from django.http import JsonResponse
from django.shortcuts import render
from rest_framework.decorators import api_view
from rest_framework.response import Response

from . import analysis, llm
from .data import THEMES
from .models import LogEntry

SYSTEM = ("You help a product engineer who just interviewed independent health practitioners. "
          "Given one problem and quotes, reply with ONE sentence: the problem in the practitioner's own words, no jargon.")


def index(request):
    return render(request, "index.html")


def health(request):
    return JsonResponse({"status": "ok"})


@api_view(["GET"])
def interviews(request):
    return Response(analysis.interviews())


@api_view(["POST"])
def extract(request):
    notes = request.data.get("interviews")
    ivs = [{"id": f"call-{i + 1}", "who": "", "notes": str(n)[:4000]} for i, n in enumerate(notes[:8])] if isinstance(notes, list) else analysis.interviews()
    problems = analysis.extract(ivs)
    source = "offline rules (no model answered)"
    visitor = request.META.get("HTTP_CF_CONNECTING_IP") or request.META.get("REMOTE_ADDR", "")
    for p in problems[:2]:
        try:
            r = llm.chat(SYSTEM, f"{p['name']}\n" + "\n".join(q["text"] for q in p["quotes"]), visitor, 80)
        except llm.LimitReached:
            source = "model limit reached for now, using offline rules"
            break
        if r:
            p["statement"] = r.text
            source = llm.source_label(r)
    return Response({"problems": problems, "statement_source": source})


@api_view(["POST"])
def score(request):
    d = request.data
    problem = d.get("problem") or {}
    if problem.get("key") not in THEMES:
        return Response({"error": "unknown problem"}, status=400)
    try:
        args = {k: float(d[k]) for k in ("adopters", "price", "rate", "day_cost", "uses_per_month") if k in d}
    except (TypeError, ValueError):
        return Response({"error": "numbers only"}, status=400)
    for k, (lo, hi) in {"adopters": (1, 1000), "price": (1, 500), "rate": (10, 500), "day_cost": (100, 3000), "uses_per_month": (0, 1000)}.items():
        if k in args and not lo <= args[k] <= hi:
            return Response({"error": f"{k} must be between {lo} and {hi}"}, status=400)
    clean = {"key": problem["key"], "share": float(problem.get("share", 0)), "hours_week": float(problem.get("hours_week", 0))}
    return Response(analysis.score(clean, **args))


@api_view(["POST"])
def brief(request):
    key, verdict = request.data.get("key"), request.data.get("verdict")
    if key not in THEMES or verdict not in ("build", "probe", "skip"):
        return Response({"error": "bad input"}, status=400)
    return Response(analysis.brief(key, verdict))


@api_view(["GET", "POST"])
def log(request):
    if request.method == "POST":
        d = request.data
        s, p, o, dec = (str(d.get(k, ""))[:400] for k in ("session", "problem", "observation", "decision"))
        if not s or p not in THEMES or not o.strip() or dec not in ("keep", "change", "kill"):
            return Response({"error": "session, problem, observation and decision (keep, change, kill) are required"}, status=400)
        LogEntry.objects.create(session=s[:40], problem=p, observation=o, decision=dec)
    s = str(request.GET.get("session") or request.data.get("session", ""))[:40]
    rows = LogEntry.objects.filter(session=s)[:20]
    return Response([{"problem": r.problem, "observation": r.observation, "decision": r.decision,
                      "at": r.created.isoformat(timespec="seconds")} for r in rows])


