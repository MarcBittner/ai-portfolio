"""Radar range equation for a small drone, Swerling 1 target, one coherent dwell."""
import math
from dataclasses import dataclass

C = 299_792_458.0
KT0 = 1.380649e-23 * 290
PFA = 1e-6
PD_REQUIRED = 0.8
NOTCH_BINS = 3  # Doppler bins around zero velocity lost to ground clutter

CONDITIONS = {
    "open": {"label": "Open field, inbound", "planned_loss_db": 0.0, "angle_deg": 0},
    "treeline": {"label": "Treeline behind target, inbound", "planned_loss_db": 6.0, "angle_deg": 0},
    "crossing": {"label": "Open field, crossing path", "planned_loss_db": 0.0, "angle_deg": 87},
}


@dataclass(frozen=True)
class Radar:
    key: str
    name: str
    kind: str
    freq_ghz: float
    avg_power_w: float
    gain_db: float
    noise_figure_db: float
    loss_db: float
    dwell_ms: float
    prf_khz: float
    revisit_s: float
    draw_w: float

    @property
    def wavelength(self) -> float:
        return C / (self.freq_ghz * 1e9)

    @property
    def min_velocity(self) -> float:
        return NOTCH_BINS * self.wavelength / (2 * self.dwell_ms / 1000)

    @property
    def max_velocity(self) -> float:
        return self.wavelength * self.prf_khz * 1000 / 4


RADARS = {
    r.key: r
    for r in (
        Radar("x", "Radar A: X-band pulse-Doppler panel", "Pulse-Doppler", 9.6, 40, 31, 5, 8, 20, 20, 2.0, 450),
        Radar("ku", "Radar B: compact Ku-band FMCW", "FMCW", 16.5, 8, 29, 6, 8, 25, 25, 1.0, 180),
        Radar("s", "Radar C: S-band pulse-Doppler array", "Pulse-Doppler", 3.3, 120, 27, 4, 7, 30, 8, 1.5, 900),
    )
}


def snr(radar: Radar, range_m: float, rcs_m2: float, extra_loss_db: float = 0.0) -> float:
    signal = (radar.avg_power_w * radar.dwell_ms / 1000 * 10 ** (radar.gain_db / 5)
              * radar.wavelength**2 * rcs_m2)
    noise = (4 * math.pi) ** 3 * KT0 * 10 ** ((radar.noise_figure_db + radar.loss_db + extra_loss_db) / 10)
    return signal / (noise * range_m**4)


def pd(radar: Radar, range_m: float, rcs_m2: float, extra_loss_db: float = 0.0) -> float:
    return PFA ** (1 / (1 + snr(radar, range_m, rcs_m2, extra_loss_db)))


def range_at_pd(radar: Radar, rcs_m2: float, extra_loss_db: float = 0.0, target_pd: float = PD_REQUIRED) -> float:
    needed = math.log(PFA) / math.log(target_pd) - 1
    return (snr(radar, 1.0, rcs_m2, extra_loss_db) / needed) ** 0.25
