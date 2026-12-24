"""A simulated stimulator: pulse delivery and the coil-position interlock. No hardware, no medical use."""
import math
from dataclasses import dataclass, field

PAUSE_MM, PAUSE_DEG = 5.0, 10.0
RESUME_MM, RESUME_DEG = 3.0, 5.0
STEP_MM, STEP_DEG = 2.0, 3.0
PULSES = 600
# iTBS delivers 600 pulses in 192 s; the simulator runs about six times faster.
PULSES_PER_SECOND = 20.0
SHIFT_AT = 240
SHIFT = (6.0, -4.0, 4.0)


class Refused(Exception):
    pass


@dataclass
class Device:
    state: str = "ready"
    pulses: float = 0.0
    x: float = 1.0
    y: float = -0.5
    tilt: float = 1.0
    pauses: int = 0
    max_offset: float = 0.0
    seconds: float = 0.0
    reason: str = ""
    shifted: bool = False
    events: list[dict] = field(default_factory=list)

    @property
    def offset(self) -> float:
        return math.hypot(self.x, self.y)

    def log(self, text: str) -> None:
        self.events = (self.events + [{"pulse": int(self.pulses), "text": text}])[-40:]

    def in_range(self, mm: float, deg: float) -> bool:
        return self.offset <= mm and abs(self.tilt) <= deg

    def command(self, name: str) -> None:
        if name == "start":
            self._require("ready")
            self._require_position("start")
            self.state = "running"
            self.log("Stimulation started")
        elif name == "pause":
            self._require("running")
            self.state, self.reason = "paused", "Paused by operator"
            self.log(self.reason)
        elif name == "resume":
            self._require("paused")
            self._require_position("resume")
            self.state, self.reason = "running", ""
            self.log("Stimulation resumed")
        elif name == "stop":
            self._require("running", "paused")
            self.state, self.reason = "stopped", "Stopped by operator"
            self.log(self.reason)
        elif name == "shift":
            self.move(*SHIFT)
            self.log("Patient moved their head")
        elif name in ("forward", "back", "up", "down", "level"):
            if name == "level":
                self.tilt = math.copysign(max(abs(self.tilt) - STEP_DEG, 0.0), self.tilt)
            else:
                dx, dy = {"forward": (1, 0), "back": (-1, 0), "up": (0, 1), "down": (0, -1)}[name]
                self.move(dx * STEP_MM, dy * STEP_MM, 0.0)
        else:
            raise Refused(f"Unknown command: {name}")
        self.check()

    def move(self, dx: float, dy: float, dtilt: float) -> None:
        self.x = max(-20.0, min(20.0, self.x + dx))
        self.y = max(-20.0, min(20.0, self.y + dy))
        self.tilt = max(-30.0, min(30.0, self.tilt + dtilt))

    def _require(self, *states: str) -> None:
        if self.state not in states:
            raise Refused(f"Not possible while the session is {self.state}")

    def _require_position(self, verb: str) -> None:
        if not self.in_range(RESUME_MM, RESUME_DEG):
            raise Refused(f"Cannot {verb}: bring the coil within {RESUME_MM:g} mm and {RESUME_DEG:g}° of the target")

    def check(self) -> None:
        """The interlock. Runs after every movement and tick, never waits for the operator."""
        if self.state == "running":
            self.max_offset = max(self.max_offset, self.offset)
            if not self.in_range(PAUSE_MM, PAUSE_DEG):
                self.state = "paused"
                self.pauses += 1
                self.reason = f"Coil off target: {self.offset:.1f} mm, tilt {abs(self.tilt):.0f}°"
                self.log("Auto-paused. " + self.reason)

    def tick(self, dt: float) -> None:
        self.check()
        if self.state != "running":
            return
        self.seconds += dt
        self.pulses = min(PULSES, self.pulses + PULSES_PER_SECOND * dt)
        if not self.shifted and self.pulses >= SHIFT_AT:
            self.shifted, self.pulses = True, float(SHIFT_AT)
            self.command("shift")
        elif self.pulses >= PULSES:
            self.state, self.reason = "completed", "All pulses delivered"
            self.log("All pulses delivered")

    def guidance(self) -> str:
        parts = []
        if abs(self.x) >= 1:
            parts.append(f"{abs(self.x):.0f} mm {'back' if self.x > 0 else 'forward'}")
        if abs(self.y) >= 1:
            parts.append(f"{abs(self.y):.0f} mm {'down' if self.y > 0 else 'up'}")
        if self.in_range(RESUME_MM, RESUME_DEG):
            return "Coil is on target"
        text = "Move the coil " + " and ".join(parts) if parts else ""
        if abs(self.tilt) > RESUME_DEG:
            text = (text + ", then level it") if text else "Level the coil"
        return text or "Move the coil closer to the target"

    def snapshot(self) -> dict:
        return {
            "state": self.state, "pulses": int(self.pulses), "total": PULSES, "x": round(self.x, 2),
            "y": round(self.y, 2), "tilt": round(self.tilt, 1), "offset": round(self.offset, 1),
            "pauses": self.pauses, "reason": self.reason, "guidance": self.guidance(),
            "can_start": self.state == "ready" and self.in_range(RESUME_MM, RESUME_DEG),
            "can_resume": self.state == "paused" and self.in_range(RESUME_MM, RESUME_DEG),
            "events": self.events,
        }

    def record(self) -> dict:
        return {
            "pulses": int(self.pulses), "planned": PULSES, "pauses": self.pauses,
            "max_offset_mm": round(self.max_offset, 1), "seconds": round(self.seconds, 1),
            "outcome": "completed" if self.state == "completed" else "stopped early",
        }
