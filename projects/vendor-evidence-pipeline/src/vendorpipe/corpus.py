"""The invented vendor's evidence pack, and the answers a reviewer expects from it."""
from pathlib import Path

DIR = Path(__file__).parent / "samples"
VENDOR = "Larkspur Payroll (invented)"
FILES = ["soc2-type2-report.pdf", "pentest-letter-scan.pdf", "security-questionnaire.xlsx", "trust-page.html",
         "continuity-plan.pdf"]
BROKEN = "continuity-plan.pdf"
GOLDEN = {"mfa": "met", "encrypt": "met", "pentest": "gap", "breach": "gap", "subproc": "met", "restore": "met"}


def load() -> dict[str, bytes]:
    files = {n: (DIR / n).read_bytes() for n in FILES}
    files[BROKEN] = files[BROKEN][: len(files[BROKEN]) // 3]
    return files


def corrected() -> bytes:
    return (DIR / BROKEN).read_bytes()
