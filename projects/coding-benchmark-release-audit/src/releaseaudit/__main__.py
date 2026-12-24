import os

import uvicorn

from .api import app
from .audit import warm

warm()
uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
