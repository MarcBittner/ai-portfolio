import os

import uvicorn

from . import board
from .app import create_app


def main():
    app = create_app()
    # Worked out once before the first visitor, so no press waits for it.
    board.practice()
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))


main()
