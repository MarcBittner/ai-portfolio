import os

from . import practice, server

server.reports()
practice.score()
httpd = server.make_server(int(os.environ.get("PORT") or 8080))
print(f"listening on {httpd.server_address[1]}", flush=True)
httpd.serve_forever()
