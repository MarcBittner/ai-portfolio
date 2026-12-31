import uvicorn

from restoreproof.api import create_app, port

uvicorn.run(create_app(), host="0.0.0.0", port=port(), access_log=False)
