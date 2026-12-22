import os

import uvicorn

from . import db, worker

db.reset()
worker.start()
uvicorn.run("menupub.api:app", host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
