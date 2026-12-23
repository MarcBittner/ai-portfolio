import logging
import os

import uvicorn

from . import db

logging.basicConfig(level=logging.INFO, format="%(message)s")
db.load()
uvicorn.run("drugref.local:app", host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
