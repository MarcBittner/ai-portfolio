import logging
import os

import uvicorn

from oneanswer.app import create_app

logging.basicConfig(level=logging.WARNING, format="%(message)s")
logging.getLogger("oneanswer.tools").setLevel(logging.INFO)
uvicorn.run(create_app(), host="0.0.0.0", port=int(os.environ.get("PORT", "8080")), access_log=False)
