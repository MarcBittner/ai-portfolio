from pathlib import Path

import pytest

import backuppath

SAMPLE = Path(backuppath.__file__).parent / "sample"


@pytest.fixture
def files() -> dict[str, str]:
    return {f.name: f.read_text() for f in SAMPLE.iterdir() if f.is_file()}


def edit(files: dict[str, str], name: str, old: str, new: str) -> dict[str, str]:
    assert files[name].count(old) >= 1, f"{old!r} is not in {name}"
    return {**files, name: files[name].replace(old, new, 1)}
