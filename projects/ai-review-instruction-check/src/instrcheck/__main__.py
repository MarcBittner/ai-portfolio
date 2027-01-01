import os

import uvicorn

from . import facts
from .api import app

facts.measured()
uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")), log_level="warning")
