"""The image test suite. Each check asks a probe one question about one image in one region."""

from typing import Protocol


class Probe(Protocol):
    def boot_seconds(self, target: str) -> float: ...
    def cloud_init_status(self, target: str) -> str: ...
    def kernel_flavour(self, target: str) -> str: ...
    def mirror_problems(self, target: str) -> list[str]: ...


FLAVOUR = {"aws": "aws", "azure": "azure", "gcp": "gcp", "oracle": "oracle"}
BOOT_LIMIT_SECONDS = 90


def check_boot(probe: Probe, target: str) -> str | None:
    seconds = probe.boot_seconds(target)
    return None if seconds <= BOOT_LIMIT_SECONDS else f"booted in {seconds:.0f} s, limit {BOOT_LIMIT_SECONDS} s"


def check_cloud_init(probe: Probe, target: str) -> str | None:
    status = probe.cloud_init_status(target)
    return None if status == "done" else f"cloud-init ended '{status}', expected 'done'"


def check_kernel(probe: Probe, target: str) -> str | None:
    want = FLAVOUR[target.split("/")[0]]
    got = probe.kernel_flavour(target)
    return None if got == want else f"kernel flavour '{got}', expected '{want}'"


def check_packages(probe: Probe, target: str) -> str | None:
    problems = probe.mirror_problems(target)
    return "; ".join(problems) or None


CHECKS = {"boot": check_boot, "cloud-init": check_cloud_init, "kernel": check_kernel, "packages": check_packages}


def run_suite(probe: Probe, targets: list[str]) -> dict[str, dict[str, str | None]]:
    return {t: {name: check(probe, t) for name, check in CHECKS.items()} for t in targets}
