"""Synthetic test history and flaky-cluster detection. Outcomes depend on the pool's
current image mix and slot density, so a config change replays to a different history."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from farm.data import FLAKY_LIFT, FLAKY_MIN_RATE, FLAKY_MIN_RUNS, Pool, hash32

RUNS = 60
BASE_PM = 8
BAD_IMAGE = "chromium-124"
BAD_IMAGE_PM = 450
HIGH_DENSITY = 5
HIGH_DENSITY_PM = 400
NOISY_PM = 120

TESTS = {
    "chromium-linux": ["upload_video", "avatar_crop", "pdf_export", "screen_share",
                       "canvas_draw", "webgl_tour", "login_sso", "cart_totals", "search_facets",
                       "invite_member", "dark_mode", "csv_import", "notifications", "billing_page"],
    "android-emu": ["checkout_android", "push_prompt", "deep_link", "camera_perm",
                    "onboarding_swipe", "offline_sync"],
    "ios-sim": ["checkout_ios", "widget_refresh", "face_id_prompt", "share_sheet"],
    "gpu-visual": ["hero_snapshot", "chart_snapshot"],
}
IMAGE_SENSITIVE = {"upload_video", "avatar_crop", "pdf_export", "screen_share", "canvas_draw",
                   "webgl_tour"}
DENSITY_SENSITIVE = {"checkout_android", "push_prompt", "deep_link", "camera_perm"}
NOISY = {"search_facets", "offline_sync"}


@dataclass
class Row:
    test: str
    pool: str
    image: str
    density: int
    failed: bool


def _image_for(pool: Pool, h: int) -> str:
    total = sum(pool.images.values())
    pick = h % total
    for name, n in sorted(pool.images.items()):
        if pick < n:
            return name
        pick -= n
    return ""


def history(pools: list[Pool]) -> list[Row]:
    rows = []
    for pool in pools:
        for ti, test in enumerate(TESTS.get(pool.name, [])):
            for r in range(RUNS):
                k = ti * 1000 + r
                image = _image_for(pool, hash32(k, 11))
                density = 1 + hash32(k, 13) % pool.slots_per_worker
                pm = BASE_PM
                if test in IMAGE_SENSITIVE and image == BAD_IMAGE:
                    pm = BAD_IMAGE_PM
                if test in DENSITY_SENSITIVE and density >= HIGH_DENSITY:
                    pm = HIGH_DENSITY_PM
                if test in NOISY:
                    pm = NOISY_PM
                rows.append(Row(test, pool.name, image, density, hash32(k, 17) % 1000 < pm))
    return rows


def _dims(row: Row) -> list[tuple[str, str]]:
    return [("image", row.image),
            ("density", "high" if row.density >= HIGH_DENSITY else "low")]


def failure_rates(rows: list[Row]) -> dict[str, tuple[int, int]]:
    out: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for r in rows:
        out[r.test][0] += r.failed
        out[r.test][1] += 1
    return {t: (a, b) for t, (a, b) in out.items()}


def clusters(rows: list[Row]) -> list[dict]:
    """A dimension value is a cluster when the tests failing there fail at least
    FLAKY_LIFT times more often than on the rest of their runs."""
    found = []
    by_test: dict[str, list[Row]] = defaultdict(list)
    for r in rows:
        by_test[r.test].append(r)
    for dim in ("image", "density"):
        values = sorted({v for r in rows for d, v in _dims(r) if d == dim})
        for value in values:
            tests, fails, runs, rest_f, rest_n = [], 0, 0, 0, 0
            for test, rs in sorted(by_test.items()):
                inside = [r for r in rs if (dim, value) in _dims(r)]
                outside = [r for r in rs if (dim, value) not in _dims(r)]
                if len(inside) < FLAKY_MIN_RUNS // 3 or not outside:
                    continue
                fi = sum(r.failed for r in inside) / len(inside)
                fo = sum(r.failed for r in outside) / len(outside)
                if fi >= FLAKY_MIN_RATE and fi >= FLAKY_LIFT * max(fo, 0.005):
                    tests.append(test)
                    fails += sum(r.failed for r in inside)
                    runs += len(inside)
                    rest_f += sum(r.failed for r in outside)
                    rest_n += len(outside)
            if len(tests) >= 2 and runs >= FLAKY_MIN_RUNS:
                found.append({"dimension": dim, "value": value, "tests": tests,
                              "failures": fails, "runs": runs,
                              "rate": round(fails / runs, 3),
                              "rest_rate": round(rest_f / rest_n, 3),
                              "pool": next(r.pool for r in rows if r.test == tests[0])})
    return found


def unclustered_flakes(rows: list[Row], found: list[dict]) -> list[str]:
    """Tests that fail often but sit in no cluster: retry or quarantine, not infra."""
    claimed = {t for c in found for t in c["tests"]}
    return sorted(t for t, (f, n) in failure_rates(rows).items()
                  if f / n >= FLAKY_MIN_RATE and t not in claimed)
