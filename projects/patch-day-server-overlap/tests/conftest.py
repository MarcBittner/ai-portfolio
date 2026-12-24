from pathlib import Path

import pytest

import patchday
from patchday.files import NAMES


@pytest.fixture
def files():
    d = Path(patchday.__file__).parent / "sample"
    return {k: (d / n).read_text() for k, n in NAMES.items()}


@pytest.fixture
def edit(files):
    def run(**changes):
        out = dict(files)
        for key, (old, new) in changes.items():
            assert old in out[key], old
            out[key] = out[key].replace(old, new)
        return out
    return run
