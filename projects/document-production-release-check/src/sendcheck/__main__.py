import os

import uvicorn

from . import api

if not api.DB.exists():
    from .build import build

    build(api.DB)
uvicorn.run(api.app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
