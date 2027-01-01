import os
from pathlib import Path

import uvicorn

from .app import create_app


def main():
    path = Path(os.environ.get("DB_PATH", "/tmp/lateship/shop.db"))
    # The database is throwaway: visitors' copies do not outlive the process.
    for old in (path, Path(f"{path}-wal"), Path(f"{path}-shm")):
        old.unlink(missing_ok=True)
    uvicorn.run(create_app(str(path)), host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))


main()
