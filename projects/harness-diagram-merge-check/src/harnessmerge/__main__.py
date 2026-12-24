import os

import uvicorn

uvicorn.run("harnessmerge.api:app", host="0.0.0.0", port=int(os.environ.get("PORT", "8080")),
            ws_max_size=65536, ws_ping_interval=20, ws_ping_timeout=20)
