"""Python interface to the SDK: ctypes over the C API, no compiled extension."""

import os
from ctypes import (
    CDLL,
    CFUNCTYPE,
    POINTER,
    Structure,
    byref,
    c_char_p,
    c_float,
    c_int,
    c_int16,
    c_size_t,
    c_uint32,
    c_uint64,
    c_void_p,
    sizeof,
)
from pathlib import Path

BUILD = Path(os.environ.get("EVSDK_BUILD", Path(__file__).resolve().parents[2] / "build"))
EVENTS = {1: "speech_start", 2: "partial", 3: "speech_end"}
BACKENDS = {1: "CPU", 2: "GPU", 4: "NPU"}


class Config(Structure):
    _fields_ = [("struct_size", c_uint32), ("sample_rate_hz", c_uint32), ("hangover_ms", c_uint32),
                ("threshold_db", c_float)]


class Event(Structure):
    _fields_ = [("type", c_uint32), ("time_ms", c_uint32), ("level_db", c_float)]


class Health(Structure):
    _fields_ = [("struct_size", c_uint32), ("samples_in", c_uint64), ("utterances", c_uint64),
                ("rejected_calls", c_uint64)]


CALLBACK = CFUNCTYPE(None, POINTER(Event), c_void_p)

core = CDLL(str(BUILD / "libevsdk.so.1"))
core.evsdk_status_name.restype = c_char_p
core.evsdk_version.restype = c_uint32
core.evsdk_create.argtypes = [POINTER(Config), POINTER(c_void_p)]
core.evsdk_start.argtypes = [c_void_p, CALLBACK, c_void_p]
core.evsdk_feed.argtypes = [c_void_p, POINTER(c_int16), c_size_t]
core.evsdk_stop.argtypes = [c_void_p]
core.evsdk_destroy.argtypes = [c_void_p]
core.evsdk_get_health.argtypes = [c_void_p, POINTER(Health)]
core.evsdk_select_backend.argtypes = [c_uint32, c_uint32]

trust = CDLL(str(BUILD / "libevsdk_trust.so"))
trust.evsdk_license_check.argtypes = [c_char_p, c_size_t, c_char_p, c_char_p, c_char_p, c_uint32, c_uint32]
trust.evsdk_pack_check.argtypes = [c_char_p, c_size_t, c_char_p, c_char_p, c_char_p, c_size_t, c_uint32]


def status_name(status: int) -> str:
    return core.evsdk_status_name(c_int(status)).decode()


def version() -> str:
    v = core.evsdk_version()
    return f"{v >> 16}.{v & 0xFFFF}"


class Session:
    def __init__(self, sample_rate_hz=16000, hangover_ms=300, threshold_db=-35.0):
        self.handle = c_void_p()
        config = Config(sizeof(Config), sample_rate_hz, hangover_ms, threshold_db)
        status = core.evsdk_create(byref(config), byref(self.handle))
        if status:
            raise ValueError(status_name(status))
        self.events: list[dict] = []
        self._callback = CALLBACK(self._on_event)

    def _on_event(self, event, _user):
        e = event.contents
        self.events.append({"type": EVENTS[e.type], "time_ms": e.time_ms, "level_db": round(e.level_db, 1)})

    def start(self) -> str:
        return status_name(core.evsdk_start(self.handle, self._callback, None))

    def feed(self, pcm) -> str:
        buf = (c_int16 * len(pcm))(*pcm)
        return status_name(core.evsdk_feed(self.handle, buf, len(pcm)))

    def stop(self) -> str:
        return status_name(core.evsdk_stop(self.handle))

    def health(self) -> dict:
        h = Health(struct_size=sizeof(Health))
        core.evsdk_get_health(self.handle, byref(h))
        return {"samples_in": h.samples_in, "utterances": h.utterances, "rejected_calls": h.rejected_calls}

    def close(self):
        if self.handle:
            core.evsdk_destroy(self.handle)
            self.handle = c_void_p()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


def select_backend(device: list[str], model: list[str]) -> str:
    bits = {name: bit for bit, name in BACKENDS.items()}
    return BACKENDS[core.evsdk_select_backend(sum(bits[d] for d in device), sum(bits[m] for m in model))]
