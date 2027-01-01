import os

import uvicorn

from . import count
from .app import app

count.trial()
count.weekend()
uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")), access_log=False)
