import os
import signal
import sys

import uvicorn

from .app import app


def main():
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")), workers=1, log_level="warning")


main()
