import os

import uvicorn

uvicorn.run("opsdesk.api:app", host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
