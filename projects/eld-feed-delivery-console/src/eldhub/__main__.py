import os

import uvicorn

from . import db, pipeline

db.reset()
pipeline.start_worker()
uvicorn.run("eldhub.api:app", host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
