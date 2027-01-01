"""Measure lastgood on a made-up 200 MB file: peak memory and time. Writes src/freeorpaid/measured.json.

    python bench/measure.py [megabytes]
"""

import json
import os
import platform
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def write(path, megabytes):
    rows = size = 0
    with open(path, "w", encoding="utf-8") as f:
        size += f.write("order_id,customer,region,amount,email,paid_on\n")
        while size < megabytes * 1_000_000:
            rows += 1
            size += f.write(f"A-{rows:09d},C{rows * 7 % 100003:06d},north,{rows % 900 + 10}.50,"
                            f"buyer{rows}@example.org,2026-12-{rows % 28 + 1:02d}\n")
    return rows


def run(folder, *args):
    """Run lastgood in a child; return its peak resident memory in KB and the seconds it took."""
    started = time.monotonic()
    pid = os.fork()
    if not pid:
        os.chdir(folder)
        os.environ["PYTHONPATH"] = str(ROOT / "tool" / "src")
        os.dup2(os.open(os.devnull, os.O_WRONLY), 1)
        os.execv(sys.executable, [sys.executable, "-S", "-m", "lastgood", *args])
    _, status, usage = os.wait4(pid, 0)
    if os.waitstatus_to_exitcode(status) > 1:
        raise SystemExit("lastgood failed")
    return usage.ru_maxrss, time.monotonic() - started


def main():
    megabytes = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "big.csv"
        rows = write(path, megabytes)
        results = [run(tmp, "accept", "big.csv"), run(tmp, "check", "big.csv")]
        size = path.stat().st_size
    result = {
        "file_mb": round(size / 1_000_000),
        "rows": rows,
        "peak_mb": round(max(r[0] for r in results) * 1024 / 1_000_000),
        "seconds": round(results[1][1]),
        "machine": f"a {os.cpu_count()}-core {platform.machine()} Linux virtual machine with Python "
                   f"{platform.python_version()}",
    }
    (ROOT / "src" / "freeorpaid" / "measured.json").write_text(json.dumps(result, indent=1) + "\n")
    print(result)


main()
