"""Finds the few network faults behind a queue of helpdesk tickets and rehearses each fix."""
from pathlib import Path


def sample_files() -> dict[str, str]:
    order = ["tickets.csv", "inventory.csv", "checks.csv", "core-sw1.log", "idf1-sw1.log", "idf2-sw1.log",
             "idf3-sw1.log", "dhcp-scopes.csv", "dhcp-leases.csv"]
    return {n: (Path(__file__).parent / "sample" / n).read_text() for n in order}
