import os
import sys

if sys.argv[1:2] == ["check"]:
    from .cli import main

    sys.exit(main(sys.argv[1:]))

import uvicorn

uvicorn.run("movecheck.api:app", host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
