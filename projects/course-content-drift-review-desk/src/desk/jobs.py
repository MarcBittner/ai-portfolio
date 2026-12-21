import json
import queue as _queue
import threading

from django.conf import settings
from django.db import close_old_connections

from . import services
from .models import Job

HANDLERS = {"scan": lambda: services.scan_all()}
_q: _queue.Queue[int] = _queue.Queue()
_lock = threading.Lock()
_worker: threading.Thread | None = None


def run_job(job_id: int) -> Job:
    job = Job.objects.get(pk=job_id)
    job.status = "running"
    job.save()
    try:
        job.result = json.dumps(HANDLERS[job.kind]())
        job.status = "done"
    except Exception as exc:  # noqa: BLE001
        job.result = json.dumps({"error": str(exc)})
        job.status = "failed"
    job.save()
    return job


def _loop() -> None:
    while True:
        jid = _q.get()
        try:
            run_job(jid)
        finally:
            close_old_connections()


def enqueue(kind: str) -> Job:
    global _worker
    job = Job.objects.create(kind=kind)
    if settings.DESK_EAGER:
        return run_job(job.pk)
    with _lock:
        if _worker is None:
            _worker = threading.Thread(target=_loop, daemon=True)
            _worker.start()
    _q.put(job.pk)
    return job
