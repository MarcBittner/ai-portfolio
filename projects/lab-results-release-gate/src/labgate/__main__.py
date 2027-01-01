import os

import uvicorn

from .api import app, counted

counted()
uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")), access_log=False)
