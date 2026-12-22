"""Content-addressed build: a target is recompiled only when its sources, headers, flags or compiler change."""

import hashlib
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

FIRMWARE = Path(__file__).parent / "firmware"
CFLAGS = ["-O2", "-fPIC", "-shared", "-Wall", "-Werror"]
TARGETS = {
    "motor_ctrl": {"sources": ["motor_ctrl.c", "protocol.h"], "controlled": True},
    "nav_filter": {"sources": ["nav_filter.c", "protocol.h"], "controlled": True},
    "battery_mgmt": {"sources": ["battery_mgmt.c"], "controlled": False},
}


class BuildError(Exception):
    pass


class Builder:
    def __init__(self, cache: Path | None = None):
        self.cache = Path(cache or tempfile.mkdtemp(prefix="benchgate-"))
        self.cc = shutil.which("gcc") or "cc"
        self.compiler = subprocess.run([self.cc, "-dumpfullversion"], check=False, capture_output=True, text=True).stdout.strip()

    def build(self, target: str, sources: dict[str, str], defines: dict[str, float] | None = None) -> dict:
        flags = CFLAGS + [f"-D{k}={v!r}" for k, v in sorted((defines or {}).items())]
        digest = hashlib.sha256(f"{self.compiler}|{flags}".encode())
        for name in TARGETS[target]["sources"]:
            digest.update(f"\0{name}\0{sources[name]}".encode())
        key = digest.hexdigest()
        out = self.cache / f"{target}-{key[:16]}.so"
        started = time.perf_counter()
        hit = out.exists()
        if not hit:
            with tempfile.TemporaryDirectory() as tmp:
                for name in TARGETS[target]["sources"]:
                    Path(tmp, name).write_text(sources[name])
                unit = [n for n in TARGETS[target]["sources"] if n.endswith(".c")]
                run = subprocess.run(
                    [self.cc, *flags, "-o", str(out), *unit], check=False, cwd=tmp, capture_output=True, text=True, timeout=60
                )
                if run.returncode:
                    raise BuildError(run.stderr[-1500:])
        return {
            "target": target,
            "key": key[:16],
            "cached": hit,
            "ms": round((time.perf_counter() - started) * 1000, 1),
            "path": out,
            "sha256": hashlib.sha256(out.read_bytes()).hexdigest(),
        }


def read_sources() -> dict[str, str]:
    return {p.name: p.read_text() for p in FIRMWARE.iterdir() if p.suffix in (".c", ".h")}
