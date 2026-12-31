import os

import uvicorn

from . import db
from .api import app

db.load()
uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")), limit_concurrency=30, access_log=False)
