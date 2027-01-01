import os

import uvicorn

from salescheck.api import app, shop

shop()
uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
