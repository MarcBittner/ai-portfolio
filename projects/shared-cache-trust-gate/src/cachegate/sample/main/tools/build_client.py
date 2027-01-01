import json
from pathlib import Path

schema = json.loads(Path("api/schema.json").read_text())
code = ["class Client:"]
for call, fields in schema.items():
    code += [f"    def {call}(self, {', '.join(fields)}):", f'        return self.post("/v1/{call}", locals())', ""]
Path("out/client.py").write_text("\n".join(code))
