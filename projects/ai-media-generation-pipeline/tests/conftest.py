import pytest

from mediagen.pipeline import Pipeline
from mediagen.service import Service
from mediagen.store import Store


@pytest.fixture
async def rig():
    store = Store()
    pipe = Pipeline(store, speed=0.0, workers=3)
    svc = Service(store, pipe)
    pipe.start()
    yield store, pipe, svc
    await pipe.stop()
