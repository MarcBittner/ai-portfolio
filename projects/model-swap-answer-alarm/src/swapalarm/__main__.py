import os

from .app import make_server

port = int(os.environ.get("PORT", "8080"))
server = make_server(port)
print(f"listening on {port}", flush=True)
server.serve_forever()
