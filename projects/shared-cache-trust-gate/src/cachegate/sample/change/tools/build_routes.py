import json
from pathlib import Path

table = {}
for route in sorted(Path("routes").glob("*.route")):
    method, path, pool = route.read_text().split()
    table[path] = {"method": method, "pool": pool.removeprefix("pool=")}

Path("out/route_table.json").write_text(json.dumps(table, indent=2) + "\n")
print(f"{len(table)} routes")
