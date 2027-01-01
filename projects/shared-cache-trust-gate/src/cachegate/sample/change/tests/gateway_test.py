import json
from pathlib import Path

conf = Path("out/gateway.conf").read_text()
gateway = json.loads(Path("config/gateway.json").read_text())
limits = json.loads(Path("config/limits.json").read_text())

assert "route /v1/chat" in conf, "the chat route is missing"

need_mb = limits["max_batch_tokens"] * gateway["kb_per_token"] // 1024
have_mb = gateway["kv_cache_mb"]
assert need_mb <= have_mb, f"a full batch needs {need_mb} MB, the KV cache has {have_mb} MB"
print(f"a full batch needs {need_mb} of {have_mb} MB")
