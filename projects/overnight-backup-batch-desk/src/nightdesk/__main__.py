import os

import uvicorn

uvicorn.run("nightdesk.api:app", host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
