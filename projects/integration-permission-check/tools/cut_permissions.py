"""Cut the published Microsoft Graph permissions file down to what the four samples need.

Usage: python tools/cut_permissions.py permissions.json YYYY-MM-DD

Every permission that lists one of the sample calls for app-only access is kept, so a call that
is unknown in the cut is unknown in the whole file too.
"""

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from permcheck.callpath import normalize
from permcheck.samples import SAMPLES

SOURCE = (
    "https://raw.githubusercontent.com/microsoftgraph/microsoft-graph-devx-content/"
    "master/permissions/new/permissions.json"
)


def main(path: str, downloaded: str) -> None:
    raw = Path(path).read_bytes()
    full = json.loads(raw)["permissions"]
    wanted = {normalize(call) for s in SAMPLES.values() for call, _ in s["calls"]}
    asked = {name for s in SAMPLES.values() for name in s["asks"]}
    kept = {}
    for name, permission in sorted(full.items()):
        scheme = permission["schemes"].get("Application")
        if not scheme:
            continue
        calls = {}
        for path_set in permission["pathSets"]:
            if "Application" not in path_set["schemeKeys"]:
                continue
            for method in path_set["methods"]:
                for graph_path, note in path_set["paths"].items():
                    if (method, graph_path) not in wanted:
                        continue
                    if "AlsoRequires" in note:
                        raise SystemExit(f"{name} {method} {graph_path} needs a second permission: not handled")
                    fields = dict(part.split("=", 1) for part in note.split(";") if "=" in part)
                    least = "Application" in fields.get("least", "").split(",")
                    calls[f"{method} {graph_path}"] = calls.get(f"{method} {graph_path}", False) or least
        if calls or name in asked:
            kept[name] = {
                "title": scheme.get("adminDisplayName", "").strip(),
                "level": scheme.get("privilegeLevel"),
                "calls": calls,
            }
    missing = asked - set(kept)
    if missing:
        raise SystemExit(f"not in the file: {sorted(missing)}")
    out = {
        "source": SOURCE,
        "downloaded": downloaded,
        "sha256_of_source": hashlib.sha256(raw).hexdigest(),
        "licence": "MIT, Copyright (c) 2020 Microsoft Graph; see LICENSE-microsoft-graph",
        "cut": "app-only entries for the calls and permissions of the sample automations",
        "permissions": kept,
    }
    target = ROOT / "src" / "permcheck" / "data" / "graph-permissions.json"
    target.write_text(json.dumps(out, indent=1) + "\n")
    print(f"{len(kept)} permissions, {target.stat().st_size} bytes")


if __name__ == "__main__":
    main(*sys.argv[1:])
