import os

import uvicorn

from loangate import db
from loangate.app import app

db.cursor().close()
uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")), log_level="warning")
