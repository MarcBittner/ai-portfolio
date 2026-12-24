"""Runs the compiled COBOL programs on real files in a folder of their own, removed afterwards."""
import os
import re
import shutil
import subprocess
import tempfile
import threading
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

BIN = Path(os.environ.get("COBOL_BIN", "/app/cobol/bin"))
DATASETS = ("PARMCARD", "PAYFILE", "ACCTFILE", "ACCTSEQ", "JOURNAL", "CHECKPT", "REJECTS", "SUSPENSE")
_slots = threading.BoundedSemaphore(4)


@dataclass
class Step:
    program: str
    code: int
    sysout: list[str]
    abend_line: int | None = None
    abend: str = ""
    seconds: float = 0


@dataclass
class Folder:
    path: Path
    steps: list[Step] = field(default_factory=list)

    def write(self, dataset: str, data: bytes):
        (self.path / dataset).write_bytes(data)

    def read(self, dataset: str) -> bytes:
        file = self.path / dataset
        return file.read_bytes() if file.exists() else b""

    def run(self, program: str) -> Step:
        env = {"PATH": "/usr/bin:/bin", "TMPDIR": str(self.path), "COB_CORE_ON_ERROR": "NONE", "LC_ALL": "C",
               "LD_LIBRARY_PATH": os.environ.get("COBOL_LIB", "")}
        env |= {f"DD_{d}": str(self.path / d) for d in DATASETS}
        done = subprocess.run([BIN / program], env=env, cwd=self.path, capture_output=True, timeout=10, check=False)
        errors = done.stderr.decode("latin-1")
        found = re.search(r"\.cbl:(\d+): error: ([^\n]*)", errors)
        step = Step(program, done.returncode, done.stdout.decode("latin-1").splitlines())
        if found:
            step.abend_line, step.abend = int(found[1]), "".join(c if c.isprintable() else "." for c in found[2])
        elif done.returncode not in (0, 4, 8, 16):
            raise RuntimeError(f"{program} ended with {done.returncode}: {errors[:200]}")
        self.steps.append(step)
        return step

    def load_accounts(self, sequential: bytes):
        self.write("ACCTSEQ", sequential)
        if self.run("utility/ACCTLOAD").code:
            raise RuntimeError("the account file could not be built")

    def unload_accounts(self) -> bytes:
        self.run("utility/ACCTUNLD")
        return self.read("ACCTSEQ")

    def post(self, release: str, restart: bool, every: int) -> Step:
        self.write("PARMCARD", f"RESTART={'Y' if restart else 'N'} EVERY={every:04}\n".encode())
        # A restart appends. The first run of the released program leaves no suspense file, so an empty one is made.
        for dataset in ("JOURNAL", "CHECKPT", "REJECTS", "SUSPENSE"):
            (self.path / dataset).touch()
        return self.run(f"{release}/PAYPOST")


@contextmanager
def folder():
    if not _slots.acquire(timeout=20):
        raise TimeoutError("busy")
    path = Path(tempfile.mkdtemp(prefix="paypost-"))
    try:
        yield Folder(path)
    finally:
        shutil.rmtree(path, ignore_errors=True)
        _slots.release()
