"""Run at image build: every Terraform module the page can produce must pass terraform validate."""

import itertools
import sys

from .check import SERVICES, static_report
from .validate import digest, terraform_validate


def modules():
    found = set()
    for service, spec in SERVICES.items():
        for count in range(len(spec["fixes"]) + 1):
            for fixes in itertools.combinations(spec["fixes"], count):
                for change in [None, *spec["changes"]]:
                    if change != "bad-indent":
                        report = static_report(service, fixes, [change] if change else [])
                        found.add(report["files"]["infra/main.tf"])
    return sorted(found)


if __name__ == "__main__":
    everything = modules()
    if errors := terraform_validate(everything):
        sys.exit("\n".join(errors))
    with open(sys.argv[1], "w") as out:
        out.write("".join(f"{digest(m)}\n" for m in everything))
    print(f"terraform validate passed for {len(everything)} modules")
