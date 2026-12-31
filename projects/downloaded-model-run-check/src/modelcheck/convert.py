"""Old pickle format to safetensors. A pickle is a list of instructions, so it is read as data first."""

import io
import pickle
import pickletools

import numpy as np
from picklescan.scanner import scan_pickle_bytes
from safetensors.numpy import save

# What a plain set of numpy weights needs, and nothing else.
ALLOWED = frozenset(
    {("numpy", "ndarray"), ("numpy", "dtype"), ("numpy._core.multiarray", "_reconstruct")}
)


class Refused(Exception):
    pass


def imports(data):
    """The functions the file would fetch, as picklescan lists them. Raises Refused if it cannot be read."""
    try:
        for _ in pickletools.genops(data):
            pass
    except Exception as e:
        raise Refused("the file could not be read to the end") from e
    scan = scan_pickle_bytes(io.BytesIO(data), "model.pkl")
    if scan.scan_err:
        raise Refused("the scanner could not read the file")
    return sorted((g.module, g.name, g.safety.value) for g in scan.globals)


def outside_list(data):
    return [f"{module}.{name}" for module, name, _ in imports(data) if (module, name) not in ALLOWED]


class _OnlyAllowed(pickle.Unpickler):
    # Second lock, from the Python manual's "Restricting Globals": the list is enforced during the load too.
    def find_class(self, module, name):
        if (module, name) not in ALLOWED:
            raise Refused(f"{module}.{name} is not on the allowed list")
        return super().find_class(module, name)


def to_safetensors(data):
    extra = outside_list(data)
    if extra:
        raise Refused(f"not on the allowed list: {', '.join(extra)}")
    try:
        weights = _OnlyAllowed(io.BytesIO(data)).load()
    except Refused:
        raise
    except Exception as e:
        raise Refused("the file could not be loaded") from e
    if not isinstance(weights, dict) or not weights or not all(
        isinstance(k, str) and isinstance(v, np.ndarray) and v.dtype.kind in "fiub" for k, v in weights.items()
    ):
        raise Refused("the file holds something other than named blocks of numbers")
    return save(weights)
