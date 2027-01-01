"""The invented client: accounts, catalogue, and emailed orders with what the sales desk entered."""
import json
from pathlib import Path

DATA = Path(__file__).parent / "data"
MONTHS = ["October", "November", "December"]
STEPS = ["customer", "po", "item", "quantity", "date"]
SHARED_MAILBOXES = {"postbox.example", "gmail.com", "outlook.com", "hotmail.com", "yahoo.com", "icloud.com"}


def _load(name: str):
    path = DATA / name
    return json.loads(path.read_text()) if path.exists() else {}


_client = _load("client.json")
ACCOUNTS: list[dict] = _client["accounts"]
ACCOUNT = {a["id"]: a for a in ACCOUNTS}
ITEMS: list[dict] = _client["items"]
ITEM = {i["code"]: i for i in ITEMS}
ORDERS: list[dict] = _load("orders.json")
ORDER = {o["id"]: o for o in ORDERS}
RECORDED: dict[str, dict] = _load("recorded.json")
