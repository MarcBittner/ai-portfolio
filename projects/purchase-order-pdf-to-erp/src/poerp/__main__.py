import os

import uvicorn

from .api import create_app

uvicorn.run(create_app(), host="0.0.0.0", port=int(os.environ.get("PORT", "8080")), access_log=False,
            log_level="warning")
