import os

import pytest

from shortlist import build, embed, fetch_model


@pytest.fixture(scope="session")
def model():
    folder = fetch_model.fetch(os.environ.get("MODEL_DIR") or os.path.expanduser("~/.cache/shortlist-model"))
    loaded = embed.load(folder)
    assert loaded is not None, "the embedding model could not be loaded"
    return loaded


@pytest.fixture(scope="session")
def database(model, tmp_path_factory):
    path = tmp_path_factory.mktemp("db") / "creators.db"
    build.build(path, model)
    return path
