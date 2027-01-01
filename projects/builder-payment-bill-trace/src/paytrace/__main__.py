import os
import shutil

import uvicorn

from .api import DATA_DIR, app

# The per-visitor databases are throwaway: a restart starts from an empty folder.
shutil.rmtree(DATA_DIR, ignore_errors=True)
DATA_DIR.mkdir(parents=True)
uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
