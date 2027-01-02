from contextlib import asynccontextmanager


@asynccontextmanager
async def open_platform(settings):
    raise NotImplementedError
    yield
