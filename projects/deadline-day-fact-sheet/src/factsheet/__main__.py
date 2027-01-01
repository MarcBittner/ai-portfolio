import os
import shutil
import tempfile
from pathlib import Path

from .server import make_server


def main():
    folder = Path(tempfile.gettempdir()) / "factsheet"
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir()
    make_server(("0.0.0.0", int(os.environ.get("PORT", "8080"))), folder).serve_forever()


if __name__ == "__main__":
    main()
