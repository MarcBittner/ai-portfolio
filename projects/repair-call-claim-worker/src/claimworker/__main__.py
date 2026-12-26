import os

import uvicorn

from . import store

store.reset()
uvicorn.run("claimworker.api:app", host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
