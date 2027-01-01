import json

with open("out/route_table.json") as f:
    routes = json.load(f)
with open("config/gateway.json") as f:
    gateway = json.load(f)

lines = [f"listen {gateway['listen_port']};"]
lines += [f"route {path} -> {r['pool']};" for path, r in routes.items()]
with open("out/gateway.conf", "w") as f:
    f.write("\n".join(lines) + "\n")
