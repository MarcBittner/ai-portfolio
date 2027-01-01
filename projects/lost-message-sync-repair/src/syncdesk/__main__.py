import os

from .app import start

start(int(os.environ.get("PORT", "8080")), "0.0.0.0").wait()
