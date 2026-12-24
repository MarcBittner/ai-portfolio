from pathlib import Path

import pytest

from portability.load import load_release, load_sites

SAMPLE = Path(__file__).parents[1] / "src/portability/sample"


@pytest.fixture
def release():
    return load_release((SAMPLE / "release.yaml").read_text())


@pytest.fixture
def sites():
    return {s.name: s for s in load_sites((SAMPLE / "sites.yaml").read_text())}
