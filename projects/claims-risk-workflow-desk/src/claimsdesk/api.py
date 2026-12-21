"""REST endpoints (Django REST Framework) over one in-memory desk."""

from __future__ import annotations

import os

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .data import ACTION_LABELS
from .evaluate import run_checks
from .workflow import Desk

DESK = Desk(pace=float(os.environ.get("CLAIMSDESK_PACE", "0.7")), start_worker=True)


def _visitor(request) -> str:
    return (
        request.headers.get("X-Visitor-Id")
        or (request.headers.get("X-Forwarded-For", "").split(",")[0].strip())
        or request.META.get("REMOTE_ADDR", "")
        or "anonymous"
    )


def _desk() -> Desk:
    return DESK


class ClaimsView(APIView):
    def get(self, request):
        return Response({"claims": _desk().list_claims(), "actions": ACTION_LABELS})


class ClaimDetailView(APIView):
    def get(self, request, claim_id: str):
        detail = _desk().claim_detail(claim_id)
        if detail is None:
            return Response({"error": "claim not found"}, status=status.HTTP_404_NOT_FOUND)
        return Response(detail)


class ReadNoteView(APIView):
    def post(self, request, claim_id: str):
        payload = request.data if isinstance(request.data, dict) else {}
        mode = str(payload.get("mode", "auto"))
        if mode not in {"auto", "ai", "rules"}:
            return Response({"error": "mode must be auto, ai or rules"}, status=status.HTTP_400_BAD_REQUEST)
        result = _desk().read_note(claim_id, mode=mode, visitor=_visitor(request))
        if result is None:
            return Response({"error": "claim not found"}, status=status.HTTP_404_NOT_FOUND)
        return Response(result)


class DecisionView(APIView):
    def post(self, request, claim_id: str):
        payload = request.data if isinstance(request.data, dict) else {}
        decision = str(payload.get("decision", ""))
        action = str(payload.get("action", ""))
        record = _desk().record_decision(claim_id, decision, action, str(payload.get("reviewer", "")), str(payload.get("note", "")))
        if record is None:
            return Response({"error": "need decision confirm|override and a known action"}, status=status.HTTP_400_BAD_REQUEST)
        return Response(record)


class InterventionQueueView(APIView):
    def get(self, request):
        return Response({"queue": _desk().intervention_queue(), "actions": ACTION_LABELS})


class IntegrationView(APIView):
    def post(self, request):
        payload = request.data if isinstance(request.data, dict) else {}
        key = str(payload.get("idempotency_key", "")).strip() or "overnight-claim-feed-2026-12-18"
        job, created = _desk().submit_feed(key)
        return Response({"job_id": job["id"], "created": created, "job": job},
                        status=status.HTTP_202_ACCEPTED if created else status.HTTP_200_OK)


class JobsView(APIView):
    def get(self, request):
        return Response({"jobs": _desk().list_jobs()})


class JobDetailView(APIView):
    def get(self, request, job_id: str):
        job = _desk().get_job(job_id)
        if job is None:
            return Response({"error": "job not found"}, status=status.HTTP_404_NOT_FOUND)
        return Response(job)


class AuditView(APIView):
    def get(self, request):
        desk = _desk()
        return Response({"entries": desk.audit.entries(), "verified": desk.audit.verify()})


class EvalView(APIView):
    def post(self, request):
        report = run_checks()
        return Response(report, status=status.HTTP_200_OK if report["failed"] == 0 else status.HTTP_500_INTERNAL_SERVER_ERROR)
