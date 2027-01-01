import os

import uvicorn

from .api import app, night_run
from .evaluate import run
from .skill import SAMPLES, load

# Built before the first visitor: the sample repository, the night and the sample skills.
night_run()
for version in ("current", *SAMPLES):
    run(tuple(load(version)))
uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
