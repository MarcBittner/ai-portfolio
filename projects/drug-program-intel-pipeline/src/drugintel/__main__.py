import os

import uvicorn

from . import pipeline

pipeline.reset()
uvicorn.run("drugintel.api:app", host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
