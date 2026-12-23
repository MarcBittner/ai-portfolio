"""Gates run on the built image itself: the Bash rootfs checks, the size budget and the vulnerability scan."""

import io
import os
import subprocess
import tarfile
import tempfile
from pathlib import Path

from .catalog import ADVISORIES
from .versions import compare

SCRIPT = Path(__file__).with_name("rootfs-check.sh")
BLOCKING = ("critical", "high")


def extract(layer: bytes, target: Path) -> None:
    with tarfile.open(fileobj=io.BytesIO(layer), mode="r:gz") as tar:
        for member in tar.getmembers():
            path = target / member.name
            if not member.isfile() or not path.resolve().is_relative_to(target.resolve()):
                raise ValueError(f"unsafe layer entry: {member.name}")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(tar.extractfile(member).read())
            os.chmod(path, member.mode)


def read_packages(root: Path) -> dict:
    packages = {}
    for block in (root / "var/lib/dpkg/status").read_text().strip().split("\n\n"):
        fields = dict(line.split(": ", 1) for line in block.splitlines())
        packages[fields["Package"]] = fields["Version"]
    return packages


def scan(packages: dict, advisories: list = ADVISORIES) -> list[dict]:
    findings = []
    for advisory in advisories:
        have = packages.get(advisory["package"])
        if have and (advisory["fixed"] is None or compare(have, advisory["fixed"]) < 0):
            findings.append({**advisory, "installed": have,
                             "blocks": advisory["fixed"] is not None and advisory["severity"] in BLOCKING})
    return findings


def inspect(image: dict, definition: dict, advisories: list = ADVISORIES) -> dict:
    """Run every gate on every platform; a check passes only if it passes on all of them."""
    service = next(iter(definition["services"].values()))
    checks, logs, findings = {}, [], []
    for platform, built in image["platforms"].items():
        with tempfile.TemporaryDirectory() as tmp:
            extract(built["layer"], Path(tmp))
            result = subprocess.run(
                ["bash", str(SCRIPT), tmp, image["user"], service["command"], str(service.get("port", ""))],
                capture_output=True, text=True, timeout=30, check=False)
            if result.returncode not in (0, 1):
                raise RuntimeError(f"rootfs check could not run: {result.stderr.strip()}")
            findings = scan(read_packages(Path(tmp)), advisories)
        logs.append(f"$ rootfs-check.sh  # linux/{platform}\n{result.stdout}")
        for line in result.stdout.splitlines():
            status, check_id, detail = line.split(" ", 2)
            if check_id not in checks or status == "FAIL":
                checks[check_id] = {"id": check_id, "ok": status == "PASS", "detail": detail}
    budget = definition["size-budget-mb"]
    checks["size-budget"] = {"id": "size-budget", "ok": image["size_mb"] <= budget,
                             "detail": f"{image['size_mb']} MB installed, budget {budget} MB"}
    return {"checks": list(checks.values()), "findings": findings, "log": "".join(logs)}
