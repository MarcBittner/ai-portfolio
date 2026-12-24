import os
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator, model_validator

from . import pipeline, sample, service

MAX_BODY = 3_000_000
CLOCK = r"^([01]\d|2[0-3]):[0-5]\d$"

app = FastAPI(title="Meter feed leak replay", description="Rebuild usage from raw meter messages and test a leak rule.")


class Meter(BaseModel):
    id: str = Field(min_length=1, max_length=40)
    name: str = Field(max_length=80)
    timezone: str = Field(max_length=40)
    work_start: str = Field(pattern=CLOCK)
    work_end: str = Field(pattern=CLOCK)
    work_days: list[int] = Field(max_length=7)
    night_lpm: float = Field(gt=0, le=100_000)
    burst_lpm: float = Field(gt=0, le=100_000)

    @field_validator("timezone")
    @classmethod
    def known_zone(cls, value):
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError, OSError):
            raise ValueError("unknown time zone") from None
        return value

    @model_validator(mode="after")
    def day_shift(self):
        if self.work_start >= self.work_end:
            raise ValueError("working hours must end after they start; overnight shifts are not supported")
        return self


class Device(BaseModel):
    meter_id: str = Field(min_length=1, max_length=40)
    serial: str = Field(min_length=1, max_length=40)
    litres_per_pulse: float = Field(gt=0, le=10_000)


class Planned(BaseModel):
    meter_id: str = Field(min_length=1, max_length=40)
    label: str = Field(min_length=1, max_length=60)
    start: str = Field(max_length=40)
    end: str = Field(max_length=40)
    max_lpm: float = Field(gt=0, le=100_000)

    @model_validator(mode="after")
    def bounded(self):
        length = pipeline.epoch(self.end) - pipeline.epoch(self.start)
        if not 0 < length <= 12 * 3600:
            raise ValueError("planned use must end after it starts and last at most 12 hours")
        return self

    def as_rule(self) -> dict:
        return {**self.model_dump(), "start": pipeline.epoch(self.start), "end": pipeline.epoch(self.end)}


class Setup(BaseModel):
    readings_csv: str | None = Field(default=None, max_length=2_000_000)
    meters: list[Meter] | None = Field(default=None, max_length=40)
    devices: list[Device] | None = Field(default=None, max_length=60)
    planned: list[Planned] = Field(default=[], max_length=50)
    sustain_minutes: int = Field(default=60, ge=5, le=720)

    @field_validator("devices")
    @classmethod
    def one_factor_per_serial(cls, value):
        if value and len({(d.meter_id, d.serial) for d in value}) != len(value):
            raise ValueError("a serial is registered twice for one meter")
        return value

    def parsed(self):
        if self.readings_csv is None:
            return service.sample_parsed()
        try:
            return pipeline.parse(self.readings_csv)
        except ValueError as error:
            raise HTTPException(422, str(error)) from None

    def meter_list(self):
        return sample.METERS if self.meters is None else [m.model_dump() for m in self.meters]

    def device_list(self):
        return sample.DEVICES if self.devices is None else [d.model_dump() for d in self.devices]

    def plans(self):
        return [p.as_rule() for p in self.planned]


class Window(Setup):
    meter_id: str = Field(max_length=40)
    start: int = Field(ge=0, le=5_000_000_000)
    at: int = Field(ge=0, le=5_000_000_000)


@app.middleware("http")
async def limit_body(request: Request, call_next):
    if request.method == "POST":
        length = request.headers.get("content-length", "")
        if not length.isdigit():
            return JSONResponse({"detail": "send a content-length"}, 411)
        if int(length) > MAX_BODY:
            return JSONResponse({"detail": "request is larger than 3 MB"}, 413)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def plain_errors(_: Request, error: RequestValidationError):
    # The default answer repeats the input, which here can be megabytes of readings.
    # Our own messages are whole sentences; the built-in ones need the field name in front.
    detail = "; ".join(
        e["msg"].removeprefix("Value error, ") if e["type"] == "value_error"
        else f"{'.'.join(str(p) for p in e['loc'][1:])}: {e['msg']}"
        for e in error.errors()[:5]
    )
    return JSONResponse({"detail": detail}, 422)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/sample")
def sample_setup():
    return {"meters": sample.METERS, "devices": sample.DEVICES, "sustain_minutes": 60,
            "install_sheet": sample.SWAPPED_DEVICE, "site_note": sample.SITE_NOTE}


@app.get("/api/sample.csv", response_class=PlainTextResponse)
def sample_file():
    return PlainTextResponse(service.sample_csv(), media_type="text/csv")


@app.post("/api/evaluate")
def evaluate(setup: Setup):
    try:
        return service.evaluate(setup.parsed(), setup.meter_list(), setup.device_list(), setup.plans(),
                                setup.sustain_minutes)
    except ValueError as error:
        raise HTTPException(422, str(error)) from None


@app.post("/api/sweep")
def sweep(setup: Setup):
    if setup.readings_csv is not None:
        raise HTTPException(422, "the rule test needs known outcomes, which only the sample week has")
    return service.sweep(setup.meter_list(), setup.device_list(), setup.plans(), setup.sustain_minutes)


@app.post("/api/evidence")
def evidence(window: Window):
    try:
        return service.evidence(window.parsed(), window.device_list(), window.meter_id, window.start, window.at)
    except ValueError as error:
        raise HTTPException(422, str(error)) from None


DIST = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
if DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(DIST / "index.html")
