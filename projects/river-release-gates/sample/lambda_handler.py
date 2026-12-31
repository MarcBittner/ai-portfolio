"""AWS Lambda entry point: one summary row per gauge."""
from hydro import feed, rainfall, stage, store


def summarise(gauge: str, info: dict, rows: list[tuple[float, float]], db) -> dict:
    store.save(db, gauge, rows)
    levels = store.stages(db, gauge)
    depth = rainfall.six_hour_total([rain for _, rain in rows])
    return {
        "gauge": gauge,
        "river": info["river"],
        "stage_ft": levels[-1],
        "rise_ft_per_hour": stage.rise_per_hour(levels),
        "category": stage.flood_category(levels[-1], info["thresholds"]),
        "rain_6h_in": depth,
        "return_period_years": rainfall.return_period(depth),
    }


def handler(event: dict, context=None) -> dict:
    gauges, observed = feed.load_gauges(), feed.load_observations()
    wanted = event.get("gauge")
    if wanted and wanted not in gauges:
        return {"status": 404, "error": "unknown gauge"}
    db = store.connect()
    rows = [summarise(g, i, observed[g], db) for g, i in gauges.items() if not wanted or g == wanted]
    return {"status": 200, "worst": stage.worst([r["category"] for r in rows]), "gauges": rows}
