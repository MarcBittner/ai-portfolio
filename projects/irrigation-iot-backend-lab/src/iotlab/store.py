"""DynamoDB-shaped tables: a device table keyed by device_id and a telemetry table keyed by (device_id, ts)."""
from __future__ import annotations

from collections import defaultdict


class Store:
    def __init__(self) -> None:
        self.devices: dict[str, dict] = {}
        self.telemetry: dict[str, list[dict]] = defaultdict(list)
        self.schedules: dict[str, dict] = {}

    def put_device(self, item: dict) -> None:
        self.devices[item["device_id"]] = item

    def put_telemetry(self, device_id: str, item: dict) -> None:
        rows = self.telemetry[device_id]
        if any(r["ts"] == item["ts"] for r in rows):
            return
        rows.append(item)
        rows.sort(key=lambda r: r["ts"])
