import os

import uvicorn

from . import db

db.create()
uvicorn.run("fryboard.api:app", host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
