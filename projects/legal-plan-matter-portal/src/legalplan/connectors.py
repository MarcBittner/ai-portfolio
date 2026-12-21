"""HTTP client for the connector microservice: retries, timeouts and a trace row per attempt."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from typing import Any

from django.conf import settings

from .models import IntegrationEvent, Matter

RETRYABLE = {429, 500, 502, 503, 504}


class ConnectorError(Exception):
    def __init__(self, service: str, detail: str, status_code: int = 0) -> None:
        super().__init__(detail)
        self.service = service
        self.detail = detail
        self.status_code = status_code


def _record(
    *,
    matter: Matter | None,
    request_id: str,
    service: str,
    endpoint: str,
    attempt: int,
    status_code: int,
    latency_ms: int,
    outcome: str,
    detail: str,
) -> None:
    IntegrationEvent.objects.create(
        matter=matter,
        request_id=request_id,
        service=service,
        endpoint=endpoint,
        method="POST",
        attempt=attempt,
        status_code=status_code,
        latency_ms=latency_ms,
        outcome=outcome,
        detail=detail[:500],
    )


def call(
    service: str,
    endpoint: str,
    payload: dict,
    *,
    request_id: str,
    matter: Matter | None = None,
    attempts: int = 1,
    timeout: float = 4.0,
) -> dict:
    """POST to the connector with bounded retries. Each attempt lands in IntegrationEvent."""
    url = settings.CONNECTOR_URL + endpoint
    data = json.dumps(payload).encode("utf-8")
    last_error = "no attempt made"
    last_status = 0
    for index in range(attempts):
        attempt = index + 1
        headers = {
            "content-type": "application/json",
            "x-request-id": request_id,
            "x-retry-attempt": str(index),
        }
        request = urllib.request.Request(url, data=data, headers=headers, method="POST")
        started = time.perf_counter()
        retry_left = attempt < attempts
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                status = response.status
                body = json.loads(response.read().decode("utf-8"))
            latency = int((time.perf_counter() - started) * 1000)
            _record(
                matter=matter,
                request_id=request_id,
                service=service,
                endpoint=endpoint,
                attempt=attempt,
                status_code=status,
                latency_ms=latency,
                outcome="ok",
                detail=f"{payload.get('matter_id', payload.get('employee_id', ''))} accepted",
            )
            return body
        except urllib.error.HTTPError as exc:
            status = exc.code
            latency = int((time.perf_counter() - started) * 1000)
            detail = _error_detail(exc)
            last_error, last_status = detail, status
            retryable = status in RETRYABLE and retry_left
            _record(
                matter=matter,
                request_id=request_id,
                service=service,
                endpoint=endpoint,
                attempt=attempt,
                status_code=status,
                latency_ms=latency,
                outcome="retry" if retryable else "failed",
                detail=detail,
            )
            if retryable:
                continue
            raise ConnectorError(service, detail, status) from exc
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            latency = int((time.perf_counter() - started) * 1000)
            last_error, last_status = str(exc), 0
            _record(
                matter=matter,
                request_id=request_id,
                service=service,
                endpoint=endpoint,
                attempt=attempt,
                status_code=0,
                latency_ms=latency,
                outcome="retry" if retry_left else "failed",
                detail=str(exc),
            )
            if retry_left:
                continue
            raise ConnectorError(service, f"connector unreachable: {exc}", 0) from exc
    raise ConnectorError(service, last_error, last_status)


def _error_detail(exc: urllib.error.HTTPError) -> str:
    try:
        raw = exc.read().decode("utf-8")
        body: Any = json.loads(raw)
        if isinstance(body, dict) and body.get("error"):
            return str(body["error"])
        return raw[:300]
    except Exception:
        return str(exc.reason or exc)


def get(path: str, timeout: float = 3.0) -> dict:
    """GET a read-only connector endpoint (no trace row; used by the status panels)."""
    request = urllib.request.Request(settings.CONNECTOR_URL + path, method="GET")
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))
