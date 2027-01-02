import os
import shutil
import tempfile
from pathlib import Path

import uvicorn

# A restart in the same container starts from an empty folder.
for old in Path(tempfile.gettempdir()).glob("guestcheck-*"):
    shutil.rmtree(old, ignore_errors=True)

uvicorn.run("guestcheck.api:app", host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
