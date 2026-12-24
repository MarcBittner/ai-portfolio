"""First-order budgets for an optical tracking payload on a host spacecraft. Angles in microradians, all values invented."""

import math

# interface parameters between the payload and the host bus / GNC (ICD)
ICD = [
    {"id": "IF-01", "key": "jitter_urad", "name": "Bus angular jitter at payload mount (1 sigma)", "owner": "Bus", "unit": "urad",
     "baseline": 40.0, "proposed": 70.0, "min": 5, "max": 150},
    {"id": "IF-02", "key": "jitter_hz", "name": "Dominant jitter frequency", "owner": "Bus", "unit": "Hz",
     "baseline": 30.0, "proposed": 55.0, "min": 5, "max": 200},
    {"id": "IF-03", "key": "attitude_urad", "name": "Attitude knowledge at payload mount (1 sigma)", "owner": "GNC", "unit": "urad",
     "baseline": 120.0, "proposed": 120.0, "min": 10, "max": 1000},
    {"id": "IF-04", "key": "gradient_c", "name": "Temperature swing across the mount", "owner": "Bus", "unit": "degC",
     "baseline": 8.0, "proposed": 12.0, "min": 0, "max": 30},
    {"id": "IF-05", "key": "bus_msg_ms", "name": "Attitude message latency", "owner": "GNC", "unit": "ms",
     "baseline": 2.0, "proposed": 2.0, "min": 0, "max": 20},
    {"id": "IF-06", "key": "power_w", "name": "Power available to the payload", "owner": "Bus", "unit": "W",
     "baseline": 95.0, "proposed": 95.0, "min": 40, "max": 200},
    {"id": "IF-07", "key": "mass_kg", "name": "Mass allocated to the payload", "owner": "Bus", "unit": "kg",
     "baseline": 24.0, "proposed": 24.0, "min": 10, "max": 60},
]

# payload design options: the trades the systems engineer can make
OPTIONS = {
    "aperture": {
        "label": "Telescope aperture",
        "choices": {"10cm": {"label": "10 cm", "gain": 1.0, "mass": 9.0, "power": 12.0},
                    "15cm": {"label": "15 cm", "gain": 2.25, "mass": 14.0, "power": 14.0},
                    "20cm": {"label": "20 cm", "gain": 4.0, "mass": 21.0, "power": 17.0}},
        "default": "10cm",
    },
    "fsm": {
        "label": "Fine steering mirror loop",
        "choices": {"200hz": {"label": "200 Hz bandwidth", "bw": 200.0, "mass": 1.2, "power": 8.0},
                    "500hz": {"label": "500 Hz bandwidth", "bw": 500.0, "mass": 1.5, "power": 14.0}},
        "default": "200hz",
    },
    "isolator": {
        "label": "Vibration isolator",
        "choices": {"none": {"label": "None", "factor": 1.0, "mass": 0.0, "power": 0.0},
                    "passive": {"label": "Passive isolator", "factor": 0.45, "mass": 2.4, "power": 0.0}},
        "default": "none",
    },
    "mount": {
        "label": "Telescope mount",
        "choices": {"aluminium": {"label": "Aluminium", "drift": 0.8, "mass": 0.0, "power": 0.0},
                    "lowcte": {"label": "Low expansion composite", "drift": 0.35, "mass": 1.2, "power": 0.0}},
        "default": "aluminium",
    },
    "processor": {
        "label": "Tracking processor",
        "choices": {"fpga": {"label": "Flight FPGA", "proc_ms": 4.0, "mass": 1.6, "power": 18.0},
                    "gpu": {"label": "Edge GPU", "proc_ms": 2.0, "mass": 2.4, "power": 34.0}},
        "default": "fpga",
    },
}
BASE_MASS_KG = 7.2
BASE_POWER_W = 34.0

IFOV_URAD = 20.0
SNR_REF, RANGE_REF_KM = 20.0, 50.0
SNR_TRACK_MIN = 5.0
ACQ_HALF_FOV_URAD = 2000.0
BEAM_HALF_URAD = 30.0
OBJECT_SIZE_M = 2.0
CAL_BIAS_URAD = 6.0
# share of the target motion that rate feed-forward does not remove
LAG_UNCOMPENSATED = 0.2
EPHEMERIS_SIGMA_M = 35.0

# hardware-in-the-loop measurements that replace the model's prediction
HIL = {"rejection_factor": 1.45, "extra_latency_ms": 2.5}


def baseline_icd() -> dict:
    return {p["key"]: p["baseline"] for p in ICD}


def default_design() -> dict:
    return {k: v["default"] for k, v in OPTIONS.items()}


def _choice(design: dict, key: str) -> dict:
    return OPTIONS[key]["choices"][design[key]]


def snr(design: dict, range_km: float) -> float:
    return SNR_REF * _choice(design, "aperture")["gain"] * (RANGE_REF_KM / range_km) ** 2


def detection_range_km(design: dict) -> float:
    return RANGE_REF_KM * math.sqrt(SNR_REF * _choice(design, "aperture")["gain"] / SNR_TRACK_MIN)


def loop_latency_ms(design: dict, icd: dict, hil: bool) -> float:
    exposure_readout = 3.0
    command = 0.5
    extra = HIL["extra_latency_ms"] if hil else 0.0
    return exposure_readout + _choice(design, "processor")["proc_ms"] + icd["bus_msg_ms"] + command + extra


def jitter_residual_urad(design: dict, icd: dict, hil: bool) -> float:
    ratio = icd["jitter_hz"] / _choice(design, "fsm")["bw"]
    rejection = ratio / math.sqrt(1 + ratio**2)
    if hil:
        rejection *= HIL["rejection_factor"]
    return icd["jitter_urad"] * _choice(design, "isolator")["factor"] * rejection


def pointing_budget(design: dict, icd: dict, range_km: float, speed_ms: float, hil: bool = False) -> dict:
    rate_urad_s = speed_ms / (range_km * 1000) * 1e6
    latency_s = loop_latency_ms(design, icd, hil) / 1000
    terms = [
        {"name": "Boresight calibration residual", "kind": "bias", "urad": CAL_BIAS_URAD, "source": "payload test"},
        {"name": "Thermal drift of the mount", "kind": "bias", "urad": _choice(design, "mount")["drift"] * icd["gradient_c"],
         "source": "IF-04, mount"},
        {"name": "Lag behind the moving object", "kind": "bias", "urad": rate_urad_s * latency_s * LAG_UNCOMPENSATED,
         "source": "IF-05, processor, speed"},
        {"name": "Jitter left after the steering mirror", "kind": "random", "urad": jitter_residual_urad(design, icd, hil),
         "source": "IF-01, IF-02, mirror, isolator"},
        {"name": "Centroid noise of the tracker", "kind": "random", "urad": IFOV_URAD / (2 * snr(design, range_km)),
         "source": "aperture, range"},
    ]
    bias = math.fsum(t["urad"] for t in terms if t["kind"] == "bias")
    rss = math.sqrt(math.fsum(t["urad"] ** 2 for t in terms if t["kind"] == "random"))
    total = bias + 3 * rss
    allowed = BEAM_HALF_URAD + (OBJECT_SIZE_M / 2) / (range_km * 1000) * 1e6
    return {"terms": terms, "bias": bias, "random_rss_1s": rss, "total_3s": total, "allowed": allowed, "margin": allowed - total,
            "snr": snr(design, range_km), "latency_ms": loop_latency_ms(design, icd, hil), "rate_urad_s": rate_urad_s}


def acquisition_timeline(design: dict, icd: dict, range_km: float) -> list[dict]:
    position = EPHEMERIS_SIGMA_M / (range_km * 1000) * 1e6
    cone = 3 * math.sqrt(icd["attitude_urad"] ** 2 + position**2)
    frames = max(1, math.ceil(cone / ACQ_HALF_FOV_URAD)) ** 2
    dwell = 0.4 if snr(design, range_km) >= 10 else 1.2
    return [
        {"step": "Slew to the cued direction", "seconds": 6.0, "note": "host attitude manoeuvre"},
        {"step": "Scan the uncertainty cone", "seconds": round(frames * (dwell + 0.6), 1),
         "note": f"{frames} frames, 3 sigma cone {cone / 1000:.1f} mrad (attitude IF-03 and object position)"},
        {"step": "Confirm detection", "seconds": round(3 * dwell, 1), "note": "3 frames"},
        {"step": "Hand off to the fine loop and settle", "seconds": 2.5, "note": "mirror takes over"},
    ]


def mass_power(design: dict) -> dict:
    picks = [_choice(design, k) for k in OPTIONS]
    return {"mass_kg": round(BASE_MASS_KG + math.fsum(p["mass"] for p in picks), 1),
            "power_w": round(BASE_POWER_W + math.fsum(p["power"] for p in picks), 1)}


def anomalies(design: dict, icd: dict) -> list[dict]:
    pairs = [
        ("SUB-TRK-01", "Tracking loop latency", "ms", loop_latency_ms(design, icd, False), loop_latency_ms(design, icd, True)),
        ("SUB-TRK-02", "Jitter left after the steering mirror", "urad", jitter_residual_urad(design, icd, False),
         jitter_residual_urad(design, icd, True)),
    ]
    return [{"requirement": req, "name": name, "unit": unit, "predicted": round(a, 1), "measured": round(b, 1),
             "over_pct": round((b / a - 1) * 100)} for req, name, unit, a, b in pairs]
