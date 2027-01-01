import shutil

import pytest

from stillcounts import build


@pytest.fixture(scope="session")
def built(tmp_path_factory):
    """One real run of the whole build: compile, run the tests under gcov, make the practice cases."""
    out = tmp_path_factory.mktemp("built")
    build.build(out)
    return out


@pytest.fixture
def copy_of(tmp_path):
    def copy(folder):
        target = tmp_path / "copy"
        shutil.copytree(folder, target)
        return target

    return copy
