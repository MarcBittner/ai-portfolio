import os

from .server import make_server

make_server("0.0.0.0", int(os.environ.get("PORT", "8080"))).serve_forever()
