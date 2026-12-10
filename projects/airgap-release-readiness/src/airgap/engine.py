from __future__ import annotations

from . import bundle as bd
from . import checks
from .sites import SITES


def signed_bundle(name: str) -> dict:
    case = SITES[name]
    signed = bd.build(case["release"])
    if case.get("tamper"):
        signed["manifest"]["bundled_images"]["key-access"] = "sha256:" + "0" * 64
    return signed


def review_site(name: str, release: str | None = None, site: dict | None = None) -> dict:
    case = SITES[name]
    signed = bd.build(release) if release else signed_bundle(name)
    where = site or case["site"]
    m = signed["manifest"]
    return {**checks.review(signed, where), "title": case["title"], "site": where,
            "bundle": {"images_in_chart": len(m["chart_images"]), "images_carried": len(m["bundled_images"]), "sboms": len(m["sbom"]),
                       "signature": signed["signature"][:32], "signature_valid": bd.verify(m, signed["signature"])}}
