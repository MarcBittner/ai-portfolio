import os

import uvicorn

from . import count, releases
from .app import app

# Read the logs and count the pairs before the first visitor waits for them.
releases.check({})
count.count()
uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT") or 8080))
