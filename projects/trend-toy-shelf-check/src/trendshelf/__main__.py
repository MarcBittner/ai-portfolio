import os

import uvicorn

from .api import app, desk


def main():
    desk()  # read the exports before the first visitor waits for them
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))


if __name__ == "__main__":
    main()
