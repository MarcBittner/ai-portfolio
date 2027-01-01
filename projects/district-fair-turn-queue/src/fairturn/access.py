"""Every route is closed unless it is named here as public. The matched route decides."""

from django.core import signing
from django.http import JsonResponse

PUBLIC = {"home", "static", "health", "info", "runs", "run", "audit", "audit_file", "reset"}
PROTECTED = {"graphql"}
SALT = "district-key"


def district_key(district, run, setting, schema="guarded"):
    return signing.dumps({"d": district, "r": run, "m": setting, "s": schema}, salt=SALT)


class CloseByDefault:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:; frame-ancestors 'self'"
        return response

    def process_view(self, request, view, args, kwargs):
        if request.resolver_match.url_name in PUBLIC:
            return None
        kind, _, key = request.headers.get("Authorization", "").partition(" ")
        try:
            if kind != "District":
                raise signing.BadSignature
            request.claims = signing.loads(key, salt=SALT, max_age=3600)
        except signing.BadSignature:
            return JsonResponse({"errors": [{"message": "A district key is needed."}]}, status=401)
        return None
