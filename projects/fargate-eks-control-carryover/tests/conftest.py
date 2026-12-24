from pathlib import Path

import pytest

import carryover

SAMPLE = Path(carryover.__file__).parent / "sample"


@pytest.fixture
def files():
    return {"task": (SAMPLE / "task-definition.json").read_text(), "tf": (SAMPLE / "platform.tf").read_text(),
            "k8s": (SAMPLE / "manifests.yaml").read_text()}
