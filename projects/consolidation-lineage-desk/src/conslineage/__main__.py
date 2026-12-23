import os

import uvicorn

from . import db

db.reset()
uvicorn.run("conslineage.api:app", host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
