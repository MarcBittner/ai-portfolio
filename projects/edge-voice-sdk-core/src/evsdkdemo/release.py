"""Release checks on the compiled library: exported symbols and a client built against 1.0."""

import os
import subprocess
from pathlib import Path

from .binding import BUILD

BASELINE = Path(os.environ.get("EVSDK_ABI", Path(__file__).resolve().parents[2] / "abi")) / "1.0"


def exported_symbols(library: Path) -> set[str]:
    """Dynamic symbols a library defines, read from its ELF .dynsym (no binutils needed at run time)."""
    data = library.read_bytes()

    def u(at, size):
        return int.from_bytes(data[at:at + size], "little")

    start, size, count = u(0x28, 8), u(0x3A, 2), u(0x3C, 2)
    sections = [start + i * size for i in range(count)]
    names = set()
    for s in sections:
        if u(s + 4, 4) != 11:
            continue
        strings = u(sections[u(s + 0x28, 4)] + 0x18, 8)
        offset, length, entry = u(s + 0x18, 8), u(s + 0x20, 8), u(s + 0x38, 8)
        for at in range(offset, offset + length, entry):
            if u(at + 6, 2) and data[at + 4] >> 4:
                begin = strings + u(at, 4)
                names.add(data[begin:data.index(b"\0", begin)].decode())
    return names


def check(variant: str) -> dict:
    lib_dir = BUILD / "broken" if variant == "broken" else BUILD
    now = exported_symbols(lib_dir / "libevsdk.so.1")
    before = set((BASELINE / "symbols.txt").read_text().split())
    run = subprocess.run([str(BUILD / "client-1.0")], capture_output=True, text=True, timeout=10,
                         env={"LD_LIBRARY_PATH": str(lib_dir)})
    removed = sorted(before - now)
    return {
        "variant": variant,
        "removed": removed,
        "added": sorted(now - before),
        "client_output": run.stdout.strip(),
        "client_ok": run.returncode == 0,
        "release": "ALLOWED" if run.returncode == 0 and not removed else "BLOCKED",
    }
