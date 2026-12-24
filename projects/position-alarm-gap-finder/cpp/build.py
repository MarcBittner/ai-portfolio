"""Builds the C++ with the compiler from the ziglang package: `python cpp/build.py wasm OUT` or `python cpp/build.py tests OUT`."""

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXPORTS = ["buffer", "max_rows", "run_batch", "run_one", "judge_log", "rate_could_be"]


def build(kind: str, out: str) -> None:
    flags = ["-std=c++20", "-O2", "-Wall", "-Wextra", "-Werror", "-fno-exceptions"]
    if kind == "wasm":
        flags += ["-s", "-target", "wasm32-wasi", "-mexec-model=reactor", *(f"-Wl,--export={name}" for name in EXPORTS)]
    source = "exports.cpp" if kind == "wasm" else "tests.cpp"
    subprocess.run([sys.executable, "-m", "ziglang", "c++", *flags, str(HERE / source), "-o", out], check=True)


if __name__ == "__main__":
    build(*sys.argv[1:])
