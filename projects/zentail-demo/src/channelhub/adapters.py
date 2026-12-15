from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import httpx

from channelhub import config

PRODUCT_FIELDS = (
    "sku", "title", "category", "brand", "upc", "color", "material", "condition",
    "weight_g", "price_cents", "qty",
)


class AdaptersDown(RuntimeError):
    pass


@dataclass
class PublishResult:
    kind: str
    external_id: str | None = None
    payload: dict[str, Any] = field(default_factory=dict)
    issues: list[dict[str, str]] = field(default_factory=list)
    retry_after_ms: int = 0


def product_json(row: dict[str, Any]) -> dict[str, Any]:
    return {k: row[k] for k in PRODUCT_FIELDS if k in row}


_client: httpx.Client | None = None
_info_cache: dict[str, Any] | None = None


def client() -> httpx.Client:
    global _client
    if _client is None:
        _client = httpx.Client(base_url=config.adapters_url(), timeout=5.0)
    return _client


def reset() -> None:
    global _client, _info_cache
    if _client is not None:
        _client.close()
    _client = None
    _info_cache = None


def _call(method: str, path: str, **kw: Any) -> httpx.Response:
    try:
        return client().request(method, path, **kw)
    except httpx.HTTPError as exc:
        raise AdaptersDown(f"channel adapters unreachable: {exc}") from exc


def info() -> dict[str, Any]:
    global _info_cache
    if _info_cache is None:
        r = _call("GET", "/v1/channels")
        r.raise_for_status()
        _info_cache = r.json()
    return _info_cache


def publish(channel: str, product: dict[str, Any]) -> PublishResult:
    r = _call("POST", f"/v1/{channel}/publish", json=product_json(product))
    if r.status_code == 200:
        body = r.json()
        return PublishResult("ok", body["external_id"], body["payload"])
    if r.status_code == 429:
        return PublishResult("rate", retry_after_ms=int(r.json().get("retry_after_ms", 100)))
    if r.status_code == 422:
        return PublishResult("invalid", issues=r.json()["issues"])
    raise AdaptersDown(f"adapter answered {r.status_code}")


def validate(channel: str, product: dict[str, Any]) -> list[dict[str, str]]:
    r = _call("POST", f"/v1/{channel}/validate", json=product_json(product))
    r.raise_for_status()
    return r.json()["issues"]


def validate_batch(products: list[dict[str, Any]]) -> dict[str, dict[str, list[dict[str, str]]]]:
    r = _call("POST", "/v1/validate-batch", json={"products": [product_json(p) for p in products]})
    r.raise_for_status()
    return r.json()["results"]


def channel_ids() -> list[str]:
    return [c["id"] for c in info()["channels"]]
