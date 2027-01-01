"""`python -m signoff seed` builds the starting registry; without an argument the app is served."""

import os
import sys

import uvicorn

from .app import create_app
from .registry import Registry

if sys.argv[1:] == ["seed"]:
    Registry(os.environ.get("STATE_DIR", "state"))
else:
    uvicorn.run(create_app(), host="0.0.0.0", port=int(os.environ.get("PORT", "8080")), log_level="warning")
