"""Downloads the released `opa` program for this processor and checks its published SHA-256."""
import hashlib
import os
import pathlib
import platform
import sys
import urllib.request

VERSION = "v1.23.3"
SUMS = {
    "amd64": "eb9f15fa31dcef64b0becae753dbd3e27ec6fe7641748614d4ea7903af50bd1c",
    "arm64": "74ebcc877967025eefbf609436ae620470ddb6a504547d577b717c5610fc85c5",
}
arch = {"x86_64": "amd64", "aarch64": "arm64", "arm64": "arm64"}[platform.machine()]
url = f"https://github.com/open-policy-agent/opa/releases/download/{VERSION}/opa_linux_{arch}_static"
data = urllib.request.urlopen(url, timeout=300).read()
if hashlib.sha256(data).hexdigest() != SUMS[arch]:
    sys.exit("opa: checksum does not match")
out = pathlib.Path(sys.argv[1])
out.parent.mkdir(parents=True, exist_ok=True)
out.write_bytes(data)
os.chmod(out, 0o755)
