from __future__ import annotations

import os

DATABASE_URL = os.environ.get("DATABASE_URL", "")
PORT = int(os.environ.get("PORT", "8080"))
SIM_BASE_URL = os.environ.get("SIM_BASE_URL", "")
SESSION_TTL_MIN = 90
HISTORY_END = "2026-12-17T18:00:00+00:00"
SEED = 20261218
FEATURES = [
    "amps_mean", "volts_mean", "volts_step", "travel_mean", "wfs_mean",
    "gas_mean", "gas_dip_frac", "heat_kj_mm",
]
FEATURE_GROUPS = {
    "gas": ["gas_mean", "gas_dip_frac"],
    "heat": ["heat_kj_mm", "travel_mean", "wfs_mean"],
    "arc": ["amps_mean", "volts_mean", "volts_step"],
}
GAS_DIP_LPM = 10.0
