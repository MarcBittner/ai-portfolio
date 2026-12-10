"""Every module in this folder that defines CONNECTOR is an integration. There is no registry to edit."""

import importlib
import inspect
import pkgutil

from alertinv.schema import Connector


def discover() -> dict[str, Connector]:
    found = {}
    for info in pkgutil.iter_modules(__path__):
        module = importlib.import_module(f"{__name__}.{info.name}")
        connector = getattr(module, "CONNECTOR", None)
        if connector:
            found[connector.name] = connector
    return found


def source_of(name: str) -> str:
    return inspect.getsource(importlib.import_module(f"{__name__}.{name}"))
