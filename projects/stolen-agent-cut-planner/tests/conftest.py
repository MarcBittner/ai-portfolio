from pathlib import Path

import pytest

from cutplan.load import load

SAMPLE = Path(__file__).parents[1] / "src/cutplan/sample"
AGENTS = {"agents/support-agent", "agents/code-review"}


def read(**change):
    files = {k: (SAMPLE / n).read_text() for k, n in
             {"iam": "iam.json", "cluster": "cluster.yaml", "log": "access.csv", "inventory": "inventory.yaml"}.items()}
    return load(**{**files, **change})


@pytest.fixture(scope="session")
def world():
    return read()
