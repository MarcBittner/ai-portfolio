import logging
import os

import uvicorn

from .app import app

logging.basicConfig(level=logging.INFO, format="%(message)s")
uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
