from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from portability.load import load_release, load_sites
from portability.main import app

SAMPLE = Path(__file__).parents[1] / "src/portability/sample"


@pytest.fixture
def release():
    return load_release((SAMPLE / "release.yaml").read_text())


@pytest.fixture
def sites():
    return {s.name: s for s in load_sites((SAMPLE / "sites.yaml").read_text())}


@pytest.fixture
def ask():
    return TestClient(app).get("/api/sample").json()
