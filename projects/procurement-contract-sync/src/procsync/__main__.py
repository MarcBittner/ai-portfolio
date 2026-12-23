import os

import uvicorn

from . import seed

seed.reset()
uvicorn.run("procsync.api:app", host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
