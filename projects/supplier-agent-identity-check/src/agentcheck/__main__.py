import os

import uvicorn

uvicorn.run("agentcheck.app:app", host="0.0.0.0", port=int(os.environ.get("PORT", "8080")), log_level="warning")
