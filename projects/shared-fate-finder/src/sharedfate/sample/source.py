from pathlib import Path

ROOT = Path(__file__).parent


def sample_files() -> dict[str, str]:
    return {str(p.relative_to(ROOT)): p.read_text() for p in sorted((ROOT / "clinic").rglob("*.py"))}


def sample_traffic() -> dict[str, float]:
    """Requests per minute for each route, the same numbers the load generator uses."""
    rows = [line.split(",") for line in (ROOT / "traffic.csv").read_text().split()[1:]]
    return {f"{method} {path}": float(rate) for method, path, rate in rows}


def example() -> str:
    return (ROOT / "example.txt").read_text()
