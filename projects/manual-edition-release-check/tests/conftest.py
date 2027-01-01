import shutil

import pytest

from editioncheck.desk import Desk


@pytest.fixture(scope="session")
def seeded(tmp_path_factory):
    """One real seed store. Every test works on its own visitor, so they share it."""
    folder = tmp_path_factory.mktemp("state")
    desk = Desk(folder)
    yield desk
    shutil.rmtree(folder, ignore_errors=True)
