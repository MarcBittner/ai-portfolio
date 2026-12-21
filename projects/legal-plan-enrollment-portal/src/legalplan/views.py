"""DRF API views under /api/v1/ plus the /health probe."""

from __future__ import annotations

from django.http import JsonResponse
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from . import seed, service
from .models import AuditEvent, IntegrationEvent, Matter, Member, WebhookEvent


def health(_request):
    code, payload = service.health_payload()
    return JsonResponse(payload, status=code)


def _member(employee_id: str) -> Member | None:
    return Member.objects.select_related("plan", "employer_group").filter(employee_id=employee_id).first()


class MetaView(APIView):
    def get(self, _request):
        return Response(service.meta_payload())


class MembersView(APIView):
    def get(self, _request):
        members = Member.objects.select_related("plan", "employer_group").order_by("employee_id")
        return Response({"members": [service.member_payload(m) for m in members]})


class EligibilityView(APIView):
    def post(self, request, employee_id: str):
        member = _member(employee_id)
        if member is None:
            return Response({"error": "unknown member"}, status=status.HTTP_404_NOT_FOUND)
        matter_type = str(request.data.get("matter_type", ""))
        try:
            result = service.verify_eligibility(member, matter_type)
        except ValueError as exc:
            return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(result)


class EnrollmentView(APIView):
    def get(self, _request):
        return Response(service.enrollment_payload())


class ElectionView(APIView):
    def post(self, request):
        member = _member(str(request.data.get("member_id", "")))
        if member is None:
            return Response({"error": "unknown member"}, status=status.HTTP_404_NOT_FOUND)
        try:
            result = service.elect_plan(
                member,
                str(request.data.get("plan_code", "")),
                service.new_request_id(),
                str(request.data.get("payroll_fault", "none")),
            )
        except ValueError as exc:
            return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(result)


class MattersView(APIView):
    def get(self, _request):
        matters = Matter.objects.select_related("member__plan").prefetch_related("events").order_by("-created_at")[:30]
        return Response({"matters": [service.matter_payload(m) for m in matters]})

    def post(self, request):
        member = _member(str(request.data.get("member_id", "")))
        if member is None:
            return Response({"error": "unknown member"}, status=status.HTTP_404_NOT_FOUND)
        try:
            matter = service.create_matter(
                member,
                str(request.data.get("matter_type", "")),
                str(request.data.get("description", "")),
                str(request.data.get("provider_fault", "none")),
            )
        except ValueError as exc:
            return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"matter": service.matter_payload(matter)}, status=status.HTTP_201_CREATED)


class MatterDetailView(APIView):
    def get(self, _request, code: str):
        matter = Matter.objects.select_related("member__plan").filter(code=code).first()
        if matter is None:
            return Response({"error": "unknown matter"}, status=status.HTTP_404_NOT_FOUND)
        return Response({"matter": service.matter_payload(matter)})


class MatterRetryView(APIView):
    def post(self, request, code: str):
        matter = Matter.objects.select_related("member__plan").filter(code=code).first()
        if matter is None:
            return Response({"error": "unknown matter"}, status=status.HTTP_404_NOT_FOUND)
        try:
            matter = service.retry_matter(matter, str(request.data.get("provider_fault", "none")))
        except ValueError as exc:
            return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"matter": service.matter_payload(matter)})


class IntegrationEventsView(APIView):
    def get(self, request):
        events = IntegrationEvent.objects.select_related("matter").order_by("-id")
        matter_code = request.query_params.get("matter", "")
        if matter_code:
            events = events.filter(matter__code=matter_code)
        try:
            limit = max(1, min(int(request.query_params.get("limit", "40")), 200))
        except ValueError:
            limit = 40
        return Response({"events": [service.event_payload(e) for e in events[:limit]]})


class EmployerFeedView(APIView):
    """Signed inbound webhook from the employer HR feed. HMAC-SHA256 in X-Signature, unique X-Event-Id."""

    def post(self, request):
        code, payload = service.process_feed_delivery(
            request.body,
            request.headers.get("X-Signature", ""),
            request.headers.get("X-Event-Id", ""),
        )
        return Response(payload, status=code)


class EmployerFeedSimulateView(APIView):
    def post(self, request):
        event_id = str(request.data.get("event_id", service.FEED_EVENT_DEFAULT))
        code, payload = service.simulate_feed_delivery(event_id)
        return Response(payload, status=code)


class WebhooksView(APIView):
    def get(self, _request):
        rows = WebhookEvent.objects.order_by("-id")[:20]
        return Response(
            {
                "webhooks": [
                    {
                        "event_id": w.event_id,
                        "event_type": w.event_type,
                        "employee_id": w.employee_id,
                        "signature_valid": w.signature_valid,
                        "processed": w.processed,
                        "summary": w.summary,
                        "received_at": w.received_at.isoformat(),
                    }
                    for w in rows
                ]
            }
        )


class AssistView(APIView):
    def post(self, request):
        member = _member(str(request.data.get("member_id", "")))
        if member is None:
            return Response({"error": "unknown member"}, status=status.HTTP_404_NOT_FOUND)
        try:
            result = service.ask_coverage(
                member,
                str(request.data.get("question", "")),
                str(request.headers.get("X-Visitor-Id", "")),
            )
        except ValueError as exc:
            return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(result)


class StandardsView(APIView):
    def get(self, _request):
        return Response(service.standards_payload())


class AuditView(APIView):
    def get(self, _request):
        rows = AuditEvent.objects.order_by("-id")[:40]
        return Response(
            {
                "audit": [
                    {"actor": a.actor, "action": a.action, "subject": a.subject, "detail": a.detail, "created_at": a.created_at.isoformat()}
                    for a in rows
                ]
            }
        )


class ResetView(APIView):
    def post(self, _request):
        seed.seed_all()
        return Response({"status": "reset", "message": "sample data restored"})
