"""A small stand-in for the product analytics tool. It applies one published rule for doubles:
a message with the same insert_id on the same device within 7 days is ignored."""

WINDOW_MS = 7 * 86_400_000


class AnalyticsStandIn:
    def __init__(self):
        self.kept: list[dict] = []
        self._seen: dict[tuple[str, str], int] = {}

    def send(self, event: dict, received: int) -> bool:
        key = (event["device_id"], event["insert_id"])
        first = self._seen.get(key)
        if first is not None and received - first <= WINDOW_MS:
            return False
        self._seen[key] = received
        self.kept.append({**event, "server_upload_time": received})
        return True
