"""Clip placement and the EU residency check."""

from __future__ import annotations

from .data import EU_REGIONS, SITES

CLIPS_PER_SITE = 20


def bucket(region: str) -> str:
    return f"protex-demo-clips-{region}"


def seed_clips() -> list[dict]:
    return [
        {"id": f"clip-{s.id}-{n:02d}", "site": s.id, "bucket_region": s.region}
        for s in SITES
        for n in range(1, CLIPS_PER_SITE + 1)
    ]


def check(clips: list[dict]) -> dict:
    site_residency = {s.id: s.residency for s in SITES}
    eu = [c for c in clips if site_residency[c["site"]] == "EU"]
    violations = [
        {"clip": c["id"], "site": c["site"], "stored_in": bucket(c["bucket_region"])}
        for c in eu
        if c["bucket_region"] not in EU_REGIONS
    ]
    by_region: dict[str, int] = {}
    for c in clips:
        by_region[c["bucket_region"]] = by_region.get(c["bucket_region"], 0) + 1
    return {
        "rule": "Clips from EU sites must be stored in an EU region bucket",
        "eu_clips": len(eu),
        "violations": violations,
        "green": not violations,
        "clips_by_bucket": [
            {"bucket": bucket(r), "region": r, "clips": n} for r, n in sorted(by_region.items())
        ],
    }


def misplace_eu_clip(clips: list[dict]) -> dict:
    for c in clips:
        if c["site"].startswith("EU-") and c["bucket_region"] in EU_REGIONS:
            c["bucket_region"] = "us-east-1"
            return c
    return clips[0]
