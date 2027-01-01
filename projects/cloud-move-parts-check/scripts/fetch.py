"""Download one release file, check its SHA-256 and take one program out of it.

    python fetch.py tofu|flux amd64|arm64 target-folder
"""

import hashlib
import io
import sys
import tarfile
import urllib.request
from pathlib import Path

RELEASES = {
    "tofu": ("https://github.com/opentofu/opentofu/releases/download/v1.13.14/tofu_1.13.14_linux_{arch}.tar.gz", {
        "amd64": "6edc1135bf241ebed97821e0e818fdc0ce4e374e1650af6591002811b3a8b09c",
        "arm64": "e266cf6a58b8e03c4ea49c1a8e56b764864f95ce2235cfbd56bf67478bf112fa",
    }),
    "flux": ("https://github.com/fluxcd/flux2/releases/download/v2.10.2/flux_2.10.2_linux_{arch}.tar.gz", {
        "amd64": "bb8d4e122bbd22224ecbbd519e0ef65d74e2468410f4293ad56926d1db769544",
        "arm64": "08465ab8689552fa14cf595e83ce643f2a8576eb8b01251d7d7e5604302a82c6",
    }),
}


def main(name: str, arch: str, folder: str) -> None:
    url, sums = RELEASES[name]
    with urllib.request.urlopen(url.format(arch=arch), timeout=300) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != sums[arch]:
        raise SystemExit(f"{name}: the download does not match its checksum")
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        program = archive.extractfile(name).read()
    target = Path(folder) / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(program)
    target.chmod(0o755)


if __name__ == "__main__":
    main(*sys.argv[1:])
