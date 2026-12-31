"""Puts the worn-disk fault under the real shred, on purpose."""

import os
import subprocess
import tempfile
from functools import cache
from pathlib import Path


@cache
def library() -> str:
    built = os.environ.get("WORN_LIB")
    if built:
        return built
    out = Path(tempfile.mkdtemp(prefix="worn-")) / "worn.so"
    source = Path(__file__).with_name("worn.c")
    subprocess.run(["cc", "-shared", "-fPIC", "-O2", "-o", str(out), str(source)], check=True)
    return str(out)


def env_for(disk: Path, blocks: list[int]) -> dict[str, str]:
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin")}
    if blocks:
        env |= {"LD_PRELOAD": library(), "WORN_DISK": str(disk), "WORN_BLOCKS": ",".join(map(str, blocks))}
    return env
