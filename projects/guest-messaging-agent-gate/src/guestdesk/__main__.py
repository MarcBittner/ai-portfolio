import os

import uvicorn

from . import service

service.reset()
uvicorn.run("guestdesk.api:app", host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
