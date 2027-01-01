import os

import uvicorn

uvicorn.run("changeornew.app:app", host="0.0.0.0", port=int(os.environ.get("PORT") or 8080))
