"""One check of one change: the 24 usual tests and the six promises, run on a platform built with it."""

import inspect

import yaml

from . import usual_tests
from .catalog import DATA
from .gateway import open_platform
from .promises import PROMISES


class Run:
    """What one promise's test found."""

    def __init__(self, limits):
        self.limits = limits
        self.tried = self.pairs = self.reused = self.handed = self.stricter = self.moved = self.passes = 0
        self.breaks = []
        self.scores = {}

    def broke(self, **facts):
        self.breaks.append(facts)


def limits():
    return yaml.safe_load((DATA / "limits.yaml").read_text())


async def usual(platform):
    failed = []
    for test in usual_tests.TESTS:
        platform.reset()
        try:
            await test(platform)
        except Exception as error:  # noqa: BLE001 - a damaged platform may fail in any way
            failed.append(f"{test.__name__}: {type(error).__name__}")
    return {"total": len(usual_tests.TESTS), "failed": failed}


async def promises(platform, only=None):
    results = []
    for number, words, test in PROMISES:
        if only and number not in only:
            continue
        run = Run(limits())
        try:
            await test(platform, run)
        except Exception as error:  # noqa: BLE001
            run.broke(kind="error", got=type(error).__name__)
        results.append({"number": number, "words": words, "holds": not run.breaks, "run": run, "test": test})
    return results


async def check(settings):
    async with open_platform(settings) as platform:
        return {"usual": await usual(platform), "promises": await promises(platform)}


def test_text(test):
    """The test and the functions it leans on, as they stand in the file."""
    module = inspect.getmodule(test)
    return "\n\n".join(inspect.getsource(f) for f in (test, *(getattr(module, n) for n in test.helpers)))
