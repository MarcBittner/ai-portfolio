"""One worker process: python -m resumegate.worker <workspace dir> <run> <lease> [<batch> <calls landed>]"""
import os
import signal
import sys
from pathlib import Path

from .engine import work
from .store import Store


def main(argv: list[str]) -> None:
    path, run, token = argv[:3]
    kill = (int(argv[3]), int(argv[4])) if len(argv) == 5 else None
    s = Store(Path(path))
    work(s, int(run), kill, lambda: os.kill(os.getpid(), signal.SIGKILL), token)
    s.close()


if __name__ == "__main__":
    main(sys.argv[1:])
