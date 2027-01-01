// The compiler settings for both parts, all taken from the one file of limits.
import { readFileSync } from "node:fs";

export const setup = JSON.parse(
  readFileSync(new URL("../src/silentsensor/static/data/setup.json", import.meta.url), "utf8"),
);

const define = (name, value) => `-D${name}=${value}`;
const v = (section, name) => setup[section][name].value;

export function flightDefines(waitMs) {
  const names = ["slow_at_mm", "landing_mm_s", "max_age_ms", "old_for_ms", "stuck_window_ms", "stuck_min_move_mm",
    "stuck_max_percent", "good_run", "last_stretch_mm", "hold_ms", "slow_high_mm_s", "slow_low_mm_s",
    "slow_low_below_mm"];
  return [
    define("FSW_WAIT_MS", waitMs),
    define("FSW_DESCENT_MM_S", v("aircraft", "descent_mm_s")),
    ...names.map((name) => define(`FSW_${name.toUpperCase()}`, v("limits", name))),
  ];
}

export function benchDefines() {
  const map = {
    START_HEIGHT_MM: ["aircraft", "start_height_mm"], DESCENT_MM_S: ["aircraft", "descent_mm_s"],
    MAX_BRAKE_MM_S2: ["aircraft", "max_brake_mm_s2"], MAX_PUSH_MM_S2: ["aircraft", "max_push_mm_s2"],
    SPEED_RESPONSE_MS: ["aircraft", "speed_response_ms"], LAG_EMPTY_MS: ["aircraft", "motor_lag_empty_ms"],
    LAG_FULL_MS: ["aircraft", "motor_lag_full_ms"], FULL_LOAD_G: ["aircraft", "full_load_g"],
    GUST_MM_S2: ["aircraft", "gust_mm_s2"], HEIGHT_NOISE_MM: ["messages", "height_noise_mm"],
    BARO_NOISE_MM: ["messages", "baro_noise_mm"], BARO_OFFSET_MM: ["messages", "baro_offset_mm"],
    SPEED_NOISE_MM_S: ["messages", "speed_noise_mm_s"], SPEED_BIAS_MM_S: ["messages", "speed_bias_mm_s"],
    PAUSE_PER_10MS: ["line", "pause_per_10ms_in_100000"], SHORT_PERCENT: ["line", "short_percent"],
    SHORT_MIN_MS: ["line", "short_min_ms"], SHORT_MAX_MS: ["line", "short_max_ms"],
    MEDIUM_PERCENT: ["line", "medium_percent"], MEDIUM_MIN_MS: ["line", "medium_min_ms"],
    MEDIUM_MAX_MS: ["line", "medium_max_ms"], LONG_MIN_MS: ["line", "long_min_ms"],
    LONG_MAX_MS: ["line", "long_max_ms"], LATE_GROWTH_PERCENT: ["line", "late_growth_percent"],
  };
  return Object.entries(map).map(([name, [section, key]]) => define(`BENCH_${name}`, v(section, key)));
}
