from pathlib import Path

ROOT = Path(__file__).parent


def sample_files() -> dict[str, str]:
    return {str(p.relative_to(ROOT)): p.read_text() for p in sorted((ROOT / "clinic").rglob("*.py"))}
