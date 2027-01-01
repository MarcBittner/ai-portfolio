import os

os.environ.setdefault("OMP_NUM_THREADS", "1")

import pytest  # noqa: E402

from birthcheck import generator, tables  # noqa: E402


@pytest.fixture(scope="session")
def built(tmp_path_factory):
    """The page's results, worked out by the same code the image build runs."""
    from birthcheck import build

    return build.build(tmp_path_factory.mktemp("build"))


@pytest.fixture(scope="session")
def frames(tmp_path_factory):
    raw, latent = generator.make()
    return tables.run(raw, tmp_path_factory.mktemp("tables")), latent
