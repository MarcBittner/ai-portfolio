import pytest

from modelback import build


@pytest.fixture(scope="session")
def workdir(tmp_path_factory):
    """One real registry for the whole run: 13 versions, the first eight in the older library."""
    target = tmp_path_factory.mktemp("world") / "registry"
    build.registry(target)
    return target


@pytest.fixture(scope="session")
def reg(workdir):
    from modelback import checker

    return checker.Registry(workdir)
