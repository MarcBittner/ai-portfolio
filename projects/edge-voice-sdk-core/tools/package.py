"""Build each target twice, pack it with fixed timestamps and compare: a package must be reproducible."""

import gzip
import hashlib
import io
import json
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGETS = {"linux-x86_64": "g++", "linux-arm64": "aarch64-linux-gnu-g++"}
MACHINES = {62: "x86-64", 183: "AArch64"}


def compile_core(compiler: str, out: Path) -> Path:
    library = out / "libevsdk.so.1"
    subprocess.run(
        [compiler, "-std=c++17", "-O2", "-fPIC", "-shared", "-Iinclude", f"-ffile-prefix-map={ROOT}=.",
         "-Wl,--version-script=src/core/exports.map", "-Wl,-soname,libevsdk.so.1",
         "src/core/session.cpp", "-o", str(library)],
        cwd=ROOT, check=True)
    return library


def archive(files: dict[str, bytes]) -> bytes:
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.USTAR_FORMAT) as tar:
        for name in sorted(files):
            info = tarfile.TarInfo(name)
            info.size, info.mode, info.mtime = len(files[name]), 0o644, 0
            tar.addfile(info, io.BytesIO(files[name]))
    return gzip.compress(raw.getvalue(), mtime=0)


def build(target: str, compiler: str) -> tuple[bytes, dict]:
    with tempfile.TemporaryDirectory() as tmp:
        library = compile_core(compiler, Path(tmp)).read_bytes()
    files = {"lib/libevsdk.so.1": library}
    for header in sorted((ROOT / "include" / "evsdk").glob("*.h")):
        files[f"include/evsdk/{header.name}"] = header.read_bytes()
    sbom = [{"file": n, "sha256": hashlib.sha256(d).hexdigest()} for n, d in sorted(files.items())]
    files["sbom.json"] = json.dumps({"package": f"evsdk-1.2-{target}", "files": sbom}, indent=2).encode()
    data = archive(files)
    machine = MACHINES.get(int.from_bytes(library[18:20], "little"), "unknown")
    return data, {"package": f"evsdk-1.2-{target}.tar.gz", "machine": machine, "files": sbom}


def main() -> int:
    dist = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist"
    dist.mkdir(parents=True, exist_ok=True)
    manifest = []
    for target, compiler in TARGETS.items():
        if not shutil.which(compiler):
            print(f"skipped {target}: {compiler} not installed")
            continue
        (first, entry), (second, _) = build(target, compiler), build(target, compiler)
        (dist / entry["package"]).write_bytes(first)
        entry |= {"sha256": hashlib.sha256(first).hexdigest(), "bytes": len(first),
                  "rebuild_identical": first == second}
        manifest.append(entry)
    (dist / "manifest.json").write_text(json.dumps(manifest, indent=2))
    return 0 if all(m["rebuild_identical"] for m in manifest) else 1


if __name__ == "__main__":
    sys.exit(main())
