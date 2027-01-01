"""Make the registry from nothing, then count all 180 cases. One command: `python -m modelback.build`."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from . import world

SRC = Path(__file__).resolve().parents[1]
OLD_PINS = [f"scikit-learn=={world.OLD_SKLEARN}", "mlflow-skinny==3.19.0", "sqlalchemy", "alembic",
            "numpy<2.3", "pandas<3", "scipy<1.16"]


def old_python(workdir: Path) -> str:
    """A second environment with the older library, as the older images had it."""
    given = os.environ.get("OLD_PYTHON")
    if given:
        return given
    venv = workdir.parent / (workdir.name + "-oldlib")
    python = venv / "bin" / "python"
    if not (venv / "ready").exists():
        subprocess.run([sys.executable, "-m", "venv", "--clear", str(venv)], check=True)
        subprocess.run([str(python), "-m", "pip", "install", "-q", "--disable-pip-version-check", *OLD_PINS],
                       check=True)
        (venv / "ready").touch()
    return str(python)


def registry(workdir: Path) -> None:
    shutil.rmtree(workdir, ignore_errors=True)
    workdir.mkdir(parents=True)
    env = {**os.environ, "PYTHONPATH": str(SRC)}
    last_old = max(world.OLD_LIBRARY_VERSIONS)
    for python, first, last in ((old_python(workdir), 1, last_old), (sys.executable, last_old + 1, world.LIVE)):
        subprocess.run([python, "-m", "modelback.registry", str(workdir), str(first), str(last)], check=True, env=env)
    from .registry import replace_files

    replace_files(workdir)


def main(argv: list[str]) -> None:
    from . import count

    workdir = Path(argv[0] if argv else ".build")
    started = time.monotonic()
    registry(workdir)
    count.write(workdir)
    print(f"done in {time.monotonic() - started:.0f} s")


if __name__ == "__main__":
    main(sys.argv[1:])
