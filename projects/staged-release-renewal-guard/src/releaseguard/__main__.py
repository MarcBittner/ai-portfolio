import os

import uvicorn

from . import seed
from .api import create_app

path = os.environ.get("FIGURES_DB", "figures.db")
if not os.path.exists(path):
    print("Building the made-up figures once; this takes about a minute.", flush=True)
    seed.build(path)
uvicorn.run(create_app(path), host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
