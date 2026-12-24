"""Each browser gets its own copy of the sample, so two visitors cannot spoil each other's run."""
import os
import re
import shutil
import tempfile
import threading
import time
import uuid
from pathlib import Path

from . import seed
from .store import Store

IDLE_SECONDS = 2 * 3600
KEEP = 150
SHARED = "0" * 32
_lock = threading.Lock()


def root() -> Path:
    p = Path(os.environ.get("TMPDIR") or tempfile.gettempdir()) / "resumegate"
    p.mkdir(parents=True, exist_ok=True)
    return p


def valid(ws: str) -> bool:
    return re.fullmatch(r"[0-9a-f]{32}", ws) is not None


def _make(path: Path) -> None:
    # Built beside the final name and moved, so a process that dies here leaves no half-filled sample.
    draft = path.with_name(f"draft-{uuid.uuid4().hex}")
    s = Store(draft)
    seed.fill(s)
    s.close()
    draft.rename(path)


def _sweep(keep: Path) -> None:
    dirs = sorted((d for d in root().iterdir() if d != keep), key=lambda d: d.stat().st_mtime, reverse=True)
    now = time.time()
    for n, d in enumerate(dirs):
        idle = now - d.stat().st_mtime
        if idle > IDLE_SECONDS or (n >= KEEP and idle > 60):
            shutil.rmtree(d, ignore_errors=True)


def path_of(ws: str) -> Path:
    path = root() / ws
    with _lock:
        if not path.exists():
            _make(path)
            _sweep(path)
        os.utime(path)
    return path


def reset(ws: str) -> None:
    with _lock:
        shutil.rmtree(root() / ws, ignore_errors=True)
