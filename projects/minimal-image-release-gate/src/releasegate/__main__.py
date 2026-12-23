"""python -m releasegate <definition.yaml> <out-dir>: build, gate and write an OCI image layout. Exit 1 if blocked."""

import json
import sys
from pathlib import Path

from . import attest, checks
from .build import build, parse
from .catalog import ARCHIVE, FIXES


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    definition = parse(Path(argv[0]).read_text())
    image = build(definition, {**{n: e["version"] for n, e in ARCHIVE.items()}, **FIXES})
    report = checks.inspect(image, definition)
    print(report["log"], end="")
    blocked = [c["id"] for c in report["checks"] if not c["ok"]] + [f["id"] for f in report["findings"] if f["blocks"]]
    if blocked:
        print(f"BLOCKED: {', '.join(blocked)}")
        return 1
    out = Path(argv[1])
    (out / "blobs" / "sha256").mkdir(parents=True, exist_ok=True)
    for digest, blob in image["blobs"].items():
        (out / "blobs" / "sha256" / digest.split(":")[1]).write_bytes(blob)
    (out / "oci-layout").write_text('{"imageLayoutVersion":"1.0.0"}')
    (out / "index.json").write_text(json.dumps(image["index"]))
    (out / "sbom.spdx.json").write_text(json.dumps(attest.sbom(definition["name"], image), indent=2))
    print(f"OK: {image['digest']} written to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
