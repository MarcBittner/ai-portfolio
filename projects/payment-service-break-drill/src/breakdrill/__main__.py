import os
import shutil
import signal
import sys
import threading

from .drill import Service
from .web import make_server


def main():
    state = os.environ.get("DRILL_STATE", "/tmp/breakdrill")
    # A throwaway service: whatever an earlier start left behind is removed.
    shutil.rmtree(state, ignore_errors=True)
    os.makedirs(state)
    service = Service(state)
    # A container that cannot put its service back should be restarted, not left half alive.
    service.give_up = lambda: os._exit(1)
    httpd = make_server(service, int(os.environ.get("PORT", "8080")))

    def start():
        try:
            service.start()
        except Exception as error:  # noqa: BLE001 - a service that cannot start must end the container, not sit there
            print(f"the payment service could not start: {error}", file=sys.stderr, flush=True)
            os._exit(1)

    def stop(*_):
        threading.Thread(target=httpd.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, stop)
    threading.Thread(target=start, daemon=True).start()
    httpd.serve_forever()
    service.stop()


if __name__ == "__main__":
    main()
