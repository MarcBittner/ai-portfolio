"""An invented GitOps repository and one pull request against it."""
from pathlib import Path

HERE = Path(__file__).parent


def read_dir(root: Path) -> dict[str, str]:
    kinds = {".yaml", ".yml", ".tf", ".csv"}
    found = (p for p in sorted(root.rglob("*")) if p.is_file() and p.suffix in kinds)
    return {p.relative_to(root).as_posix(): p.read_text() for p in found}


def main_files() -> dict[str, str]:
    return read_dir(HERE / "main")


def change_files() -> dict[str, str]:
    return main_files() | read_dir(HERE / "change")
