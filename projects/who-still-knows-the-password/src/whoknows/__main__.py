import os

from .server import make_server

make_server(int(os.environ.get("PORT", "8080"))).serve_forever()
