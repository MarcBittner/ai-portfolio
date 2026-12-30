"""What would make the same script give another result next month, and an Apptainer file that pins it."""

import re

_MODULE = re.compile(r"^\s*module\s+(?:load|add)\s+(.+)$")
_PIP = re.compile(r"\bpip3?\s+install\s+(.+)$")
_IMAGE = re.compile(r"docker://([\w./:@-]{1,200})")


def _scan(body):
    modules, packages, images = [], [], []
    for line in body:
        code = line.split(" #")[0].rstrip("\\ ")
        if code.lstrip().startswith("#"):
            continue
        if m := _MODULE.search(code):
            modules += m[1].split()
        if m := _PIP.search(code):
            packages += [w for w in m[1].split() if re.fullmatch(r"[A-Za-z][\w.\[\]-]{0,80}([=<>!~]=?[\w.*]+)?", w)]
        images += _IMAGE.findall(code)
    return modules, packages, images


def _floating(image):
    if "@sha256:" in image:
        return False
    last = image.rsplit("/", 1)[-1]
    return ":" not in last or last.endswith(":latest")


def checks(body):
    modules, packages, images = _scan(body)
    found = []
    for name in modules:
        if "/" not in name:
            found.append({"what": f"module {name} has no version",
                          "fix": f"module load {name}/<version> (see: module avail {name})"})
    for package in packages:
        if "==" not in package:
            found.append({"what": f"pip package {package} is not pinned", "fix": f"{package}==<version>"})
    for image in images:
        if _floating(image):
            found.append({"what": f"container image {image} can change under you",
                          "fix": "pull it once, then name it by @sha256 digest"})
    if packages:
        found.append({"what": "packages are installed while the job runs",
                      "fix": "build them into the container below"})
    if not any(re.match(r"\s*set\s+-\w*e", line) for line in body):
        found.append({"what": "no set -euo pipefail: a failed step does not stop the job",
                      "fix": "add set -euo pipefail above the first command"})
    return found


def apptainer(body):
    _, packages, images = _scan(body)
    base = images[0] if images else "python:3.11-slim"
    lines = ["Bootstrap: docker", f"From: {base}"]
    if _floating(base):
        lines.append("# Replace the tag with @sha256:<digest> before you build.")
    if packages:
        pins = " ".join(f"'{p}'" if "==" in p else f"'{p}==<version>'" for p in packages)
        lines += ["", "%post", f"    pip install --no-cache-dir {pins}"]
    lines += ["", "%environment", "    export PYTHONHASHSEED=0", "", "%runscript", '    exec "$@"']
    return "\n".join(lines) + "\n"
