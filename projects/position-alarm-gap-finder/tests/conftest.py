import os
import struct
import sys
import tempfile
from pathlib import Path

import pytest
import wasmtime

# The app reads this folder when it is imported; the built page is not needed for these tests.
os.environ["WEB_DIST"] = tempfile.mkdtemp()
Path(os.environ["WEB_DIST"], "index.html").write_text("<title>page</title>")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "cpp"))

from build import build

NOW = {"gate": 4, "growth": 0, "scale": 0.05, "reject": 1, "limit": 1, "time": 0.5, "sigmas": 5}


class Filter:
    """The same WebAssembly file the page loads."""

    def __init__(self, path):
        engine = wasmtime.Engine()
        linker, self.store = wasmtime.Linker(engine), wasmtime.Store(engine)
        linker.define_wasi()
        self.store.set_wasi(wasmtime.WasiConfig())
        self.exports = linker.instantiate(self.store, wasmtime.Module.from_file(engine, str(path))).exports(self.store)
        if "_initialize" in self.exports:
            self.exports["_initialize"](self.store)
        self.at = self.call("buffer")

    def call(self, name, *args):
        return self.exports[name](self.store, *args)

    def write(self, *numbers):
        self.exports["memory"].write(self.store, struct.pack(f"<{len(numbers)}d", *numbers), self.at)

    def read(self, count):
        return struct.unpack(f"<{count}d", self.exports["memory"].read(self.store, self.at, self.at + 8 * count))

    def batch(self, fault=0, size=0.0, runs=300, gap=30, start=22, length=26, stop=0, **settings):
        self.write(*(NOW | settings).values(), fault, size, start, length, 20, gap)
        self.call("run_batch", runs, 1, stop)
        return dict(zip(("runs", "missed", "alarms", "p95", "worst", "delay", "seed"), self.read(7), strict=True))


@pytest.fixture(scope="session")
def wasm(tmp_path_factory):
    out = tmp_path_factory.mktemp("wasm") / "filter.wasm"
    build("wasm", str(out))
    return Filter(out)
