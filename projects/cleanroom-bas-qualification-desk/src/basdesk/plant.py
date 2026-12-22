"""Simulated cleanroom suite: an air handler holding room pressure and supply air temperature, with BACnet-style points."""
from __future__ import annotations

from dataclasses import dataclass, field, replace

STEP_S = 5
ALARM_DELAY_S = 60
PRESSURE_DELAY_S = 30


@dataclass(frozen=True)
class Tuning:
    kp: float
    ki: float


@dataclass(frozen=True)
class Config:
    pressure_sp: float = 15.0
    temp_sp: float = 13.0
    pressure_loop: Tuning = Tuning(2.0, 0.20)
    temp_loop: Tuning = Tuning(6.0, 0.20)
    pressure_low: float = 10.0
    temp_high: float = 15.0
    door_interlock: bool = True


@dataclass(frozen=True)
class Fault:
    key: str
    title: str


FAULTS = {
    f.key: f
    for f in (
        Fault("damper", "Return damper actuator stuck open"),
        Fault("sensor", "Room pressure transmitter drifting high"),
        Fault("valve", "Chilled water valve stuck nearly closed"),
        Fault("filter", "HEPA filter loading up"),
        Fault("fan", "Supply fan drive belt broken"),
    )
}


class PID:
    def __init__(self, tuning: Tuning, bias: float):
        self.t = tuning
        self.integral = bias

    def step(self, error: float, dt: float) -> float:
        p = self.t.kp * error
        candidate = self.integral + self.t.ki * error * dt
        out = p + candidate
        if 0.0 <= out <= 100.0:
            self.integral = candidate
        return min(100.0, max(0.0, out))


@dataclass
class Sample:
    t: int
    room_pressure: float
    true_pressure: float
    supply_temp: float
    fan_speed: float
    chw_valve: float
    damper_cmd: float
    damper_pos: float
    filter_dp: float
    airflow: float
    door_open: bool


@dataclass
class Alarm:
    t: int
    point: str
    priority: str
    text: str


@dataclass
class Run:
    samples: list[Sample] = field(default_factory=list)
    alarms: list[Alarm] = field(default_factory=list)


def simulate(cfg: Config, seconds: int = 900, fault: str | None = None, fault_at: int = 300,
             door_at: int | None = None, door_for: int = 45) -> Run:
    if fault is not None and fault not in FAULTS:
        raise KeyError(fault)
    fan_pid = PID(cfg.pressure_loop, 55.0)
    chw_pid = PID(cfg.temp_loop, 40.0)
    pressure, temp = cfg.pressure_sp, cfg.temp_sp
    run = Run()
    over: dict[str, int] = {}
    active: set[str] = set()
    for t in range(0, seconds + STEP_S, STEP_S):
        on = fault is not None and t >= fault_at
        age = t - fault_at if on else 0
        door = door_at is not None and door_at <= t < door_at + door_for
        drift = min(8.0, age * 0.05) if fault == "sensor" else 0.0
        measured = pressure + drift
        held = fan_pid.integral
        fan = fan_pid.step(cfg.pressure_sp - measured, STEP_S)
        if door and cfg.door_interlock:
            fan_pid.integral = held
        valve_cmd = chw_pid.step(temp - cfg.temp_sp, STEP_S)
        damper_cmd = 35.0
        damper_pos = 75.0 if fault == "damper" and on else damper_cmd
        valve_pos = 8.0 if fault == "valve" and on else valve_cmd
        loading = min(1.0, age / 400) if fault == "filter" else 0.0
        airflow = fan * (0.2 if fault == "fan" and on else 1.0 - 0.45 * loading)
        target_p = 15.0 + 0.55 * (airflow - 55.0) - 0.22 * (damper_pos - 35.0) - (30.0 if door else 0.0)
        target_t = 13.0 - 0.09 * (valve_pos - 40.0)
        pressure += (target_p - pressure) * 0.35
        temp += (target_t - temp) * 0.08
        filter_dp = 120.0 + 180.0 * loading
        s = Sample(t, round(pressure + drift, 2), round(pressure, 2), round(temp, 2), round(fan, 1),
                   round(valve_cmd, 1), damper_cmd, damper_pos, round(filter_dp, 1), round(airflow, 1), door)
        run.samples.append(s)
        checks = (
            ("AI-1 RoomPressure", "P1", s.room_pressure < cfg.pressure_low and not (door and cfg.door_interlock),
             f"Room pressure below {cfg.pressure_low:g} Pa"),
            ("AI-2 SupplyAirTemp", "P2", s.supply_temp > cfg.temp_high, f"Supply air above {cfg.temp_high:g} C"),
            ("AI-3 FilterDP", "P3", s.filter_dp > 250.0, "Filter pressure drop above 250 Pa"),
            ("AV-1 Balance", "P2", abs(s.damper_pos - s.damper_cmd) > 10.0, "Damper position does not match command"),
            ("AI-4 RefPressure", "P2", abs(s.room_pressure - s.true_pressure) > 3.0,
             "Room pressure disagrees with the reference gauge"),
        )
        for point, prio, bad, text in checks:
            over[point] = over.get(point, 0) + STEP_S if bad else 0
            delay = PRESSURE_DELAY_S if point == "AI-1 RoomPressure" else ALARM_DELAY_S
            if over[point] >= delay and point not in active:
                active.add(point)
                run.alarms.append(Alarm(t, point, prio, text))
    return run


POINTS = [
    ("AI-1", "RoomPressure", "Pa", "analog input", "room_pressure"),
    ("AI-2", "SupplyAirTemp", "C", "analog input", "supply_temp"),
    ("AI-3", "FilterDP", "Pa", "analog input", "filter_dp"),
    ("AO-1", "SupplyFanSpeed", "%", "analog output", "fan_speed"),
    ("AO-2", "ChilledWaterValve", "%", "analog output", "chw_valve"),
    ("AO-3", "ReturnDamper", "%", "analog output", "damper_cmd"),
    ("AI-5", "ReturnDamperFeedback", "%", "analog input", "damper_pos"),
    ("AI-4", "ReferencePressure", "Pa", "analog input", "true_pressure"),
    ("BI-1", "RoomDoor", "open", "binary input", "door_open"),
]


def with_changes(cfg: Config, **changes) -> Config:
    return replace(cfg, **changes)
