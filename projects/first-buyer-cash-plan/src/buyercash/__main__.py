import os

from buyercash.server import make_server

make_server(int(os.environ.get("PORT", "8080"))).serve_forever()
