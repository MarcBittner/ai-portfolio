"""One worker process, standing in for a runner pod: lease a run, execute it, keep the lease alive."""
import asyncio
import os
import signal
import sys
import threading
import time
import traceback

from . import agents
from .store import Store

LEASE = float(os.environ.get("LEASE_SECONDS", "6"))


def crash() -> None:
    os.kill(os.getpid(), signal.SIGKILL)


def work_one(store: Store, owner: str, kill=crash) -> bool:
    run = store.claim(owner, LEASE)
    if run is None:
        return False
    done = threading.Event()

    def beat():
        while not done.wait(LEASE / 3):
            store.heartbeat(run["id"], owner, LEASE)

    threading.Thread(target=beat, daemon=True).start()
    try:
        store.finish(run["id"], owner, "succeeded", asyncio.run(agents.execute(store, run, owner, kill)))
    except Exception as exc:
        traceback.print_exc()
        store.finish(run["id"], owner, "failed", {"error": f"{type(exc).__name__}: {exc}"[:300]})
    finally:
        done.set()
    return True


def main() -> None:
    store, owner, parent = Store(), sys.argv[1], os.getppid()
    while os.getppid() == parent:
        if not work_one(store, owner):
            time.sleep(0.3)


if __name__ == "__main__":
    main()
