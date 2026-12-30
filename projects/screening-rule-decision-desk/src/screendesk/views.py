from pathlib import Path

from django.http import HttpResponse, JsonResponse
from rest_framework import serializers
from rest_framework.decorators import api_view
from rest_framework.response import Response

from . import facts, rules

STATIC = Path(__file__).parent / "static"
TYPES = {"index.html": "text/html; charset=utf-8", "app.js": "text/javascript; charset=utf-8",
         "style.css": "text/css; charset=utf-8"}

RulesSerializer = type("RulesSerializer", (serializers.Serializer,), {
    k: serializers.IntegerField(min_value=lo, max_value=hi, default=rules.DEFAULTS[k])
    for k, (lo, hi) in rules.LIMITS.items()
})


def _rules(data):
    if not isinstance(data, dict):
        raise serializers.ValidationError({"rules": ["Send a JSON object."]})
    unknown = sorted(set(data) - set(rules.DEFAULTS))
    if unknown:
        raise serializers.ValidationError({k: ["Unknown rule."] for k in unknown[:5]})
    s = RulesSerializer(data=data)
    s.is_valid(raise_exception=True)
    r = dict(s.validated_data)
    if r["review_score"] > r["clear_score"]:
        raise serializers.ValidationError({"review_score": ["Must not be above clear_score."]})
    return r


@api_view(["GET"])
def rule_list(request):
    return Response({"defaults": rules.DEFAULTS, "limits": rules.LIMITS})


@api_view(["POST"])
def screen(request):
    return Response(rules.compare(facts.load_cached(), _rules(request.data)))


@api_view(["GET"])
def applicant(request, ref):
    a = next((a for a in facts.load_cached() if a["ref"] == ref), None)
    if a is None:
        return Response({"ref": ["No such application."]}, status=404)
    return Response(a)


@api_view(["POST"])
def queries(request):
    return Response({"ways": facts.measure()})


def health(request):
    return JsonResponse({"ok": True})


def page(request, name="index.html"):
    if name not in TYPES:
        return HttpResponse(status=404)
    res = HttpResponse((STATIC / name).read_bytes(), content_type=TYPES[name])
    res["Cache-Control"] = "no-cache"
    res["Content-Security-Policy"] = "default-src 'self'"
    return res
