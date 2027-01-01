"""The desk reaches the ERP only through this HTTP client."""

import json
import urllib.error
import urllib.request
from urllib.parse import quote


class ErpUnavailable(Exception):
    pass


class ErpRefused(Exception):
    pass


class ErpClient:
    def __init__(self, base: str):
        self.base = base.rstrip("/")

    def _call(self, method: str, path: str, body=None):
        request = urllib.request.Request(
            self.base + path, None if body is None else json.dumps(body).encode(),
            {"Content-Type": "application/json"}, method=method)
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            if error.code == 409:
                raise ErpRefused(json.load(error).get("error", "refused")) from error
            raise ErpUnavailable(f"ERP answered {error.code}") from error
        except OSError as error:
            raise ErpUnavailable("ERP not reachable") from error

    def orders(self, tenant: str) -> list[dict]:
        return self._call("GET", f"/t/{tenant}/orders")

    def put_order(self, tenant: str, order: dict) -> str:
        return self._call("PUT", f"/t/{tenant}/orders", order)["number"]

    def stock(self, tenant: str, exclude: str = "") -> dict:
        return self._call("GET", f"/t/{tenant}/stock?exclude={quote(exclude)}")

    def set_stock(self, tenant: str, sku: str, on_hand: int) -> None:
        self._call("PUT", f"/t/{tenant}/stock/{sku}", {"on_hand": on_hand})

    def is_down(self, tenant: str) -> bool:
        return self._call("GET", f"/t/{tenant}/down")["down"]

    def set_down(self, tenant: str, down: bool) -> None:
        self._call("PUT", f"/t/{tenant}/down", {"down": down})

    def clear(self, tenant: str) -> None:
        self._call("DELETE", f"/t/{tenant}")
