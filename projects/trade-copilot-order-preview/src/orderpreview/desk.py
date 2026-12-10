"""One trading session. The copilot can only produce previews; `confirm` is the single path
that writes, and it is not a tool the model can call."""

import threading
import time
from collections.abc import Iterator

from . import audit, intent, preview
from .market import Account, Market

PREVIEW_TTL_S = 300
RATE_LIMIT, RATE_WINDOW_S = 20, 60


class Refused(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


class Desk:
    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.market = Market()
        self.account = Account()
        self.log = audit.Log()
        self.previews: dict[str, dict] = {}
        self.orders: dict[str, dict] = {}  # keyed by preview id: the idempotency key
        self.quote_cache: dict[tuple, dict] = {}
        self.calls: list[float] = []
        self.feed_down = False
        self.lock = threading.RLock()

    def allow_request(self) -> None:
        with self.lock:
            now = self.clock()
            self.calls = [t for t in self.calls if now - t < RATE_WINDOW_S]
            if len(self.calls) >= RATE_LIMIT:
                raise Refused("rate_limited", f"More than {RATE_LIMIT} requests in a minute.")
            self.calls.append(now)

    def fetch_quote(self, symbol: str) -> Iterator[dict]:
        """Yields trace events; the last one carries the quote. Retries, then a backup feed."""
        key = (symbol, self.market.version)
        if key in self.quote_cache:
            yield step("quote", "cache hit for this market tick", quote=self.quote_cache[key])
            return
        source = "primary feed"
        if self.feed_down:
            for attempt in (1, 2):
                yield step("quote", f"primary feed timed out (attempt {attempt} of 2)", ok=False)
                time.sleep(0.05 * attempt)
            source = "backup feed"
        q = self.quote_cache[key] = self.market.quote(symbol)
        yield step("quote", f"{symbol} from {source}", quote=q)

    def ask(self, text: str, use_model: bool, role: str, visitor: str = "") -> Iterator[dict]:
        """The copilot turn, streamed one event per step."""
        started = time.perf_counter()
        yield step("auth", f"signed in as {role}; the copilot may read and preview, never send")
        self.allow_request()
        yield step("read", "reading the request" + (" with the model" if use_model else ""))
        try:
            order, source, why = intent.read(text, self.account.positions, use_model, visitor)
        except intent.Unclear as e:
            with self.lock:
                self.log.add("question", role, {"text": text, "answer": str(e)})
            yield {"type": "clarify", "message": str(e)}
            return
        yield step("read", f"understood by: {source}" + (f" ({why})" if why else ""))
        quote = None
        for ev in self.fetch_quote(order["symbol"]):
            quote = ev.get("quote", quote)
            yield ev
        with self.lock:
            account = self.account.snapshot()
            yield_account = step(
                "account", f"holding {account['positions'].get(order['symbol'], 0)} "
                f"{order['symbol']}, buying power {preview.money(preview.buying_power(account))}")
            p = preview.build(order, quote, account)
            pid = f"pv-{len(self.previews) + 1}"
            self.previews[pid] = {"preview": p, "expires": self.clock() + PREVIEW_TTL_S}
            self.log.add("preview", role, {"preview_id": pid, "text": text, "read_by": source,
                                           "preview": p})
        yield yield_account
        failed = sum(not c["ok"] for c in p["checks"])
        yield step("risk", f"{len(p['checks'])} checks, {failed} failed", ok=not failed)
        for sentence in preview.explain(p):
            yield {"type": "why", "text": sentence}
        yield {"type": "preview", "preview_id": pid, "preview": p, "read_by": source,
               "model_note": why, "ms": round((time.perf_counter() - started) * 1000)}

    def confirm(self, pid: str, seen_hash: str, role: str,
                disabled: frozenset = frozenset()) -> dict:
        with self.lock:
            entry = self.previews.get(pid)
            if not entry:
                raise Refused("unknown_preview", "No such preview.")
            p = entry["preview"]

            def refuse(code: str, message: str):
                self.log.add("refused", role, {"preview_id": pid, "code": code})
                raise Refused(code, message)

            if role != "trader" and "authz" not in disabled:
                refuse("not_allowed", "A read-only user cannot send orders.")
            if seen_hash != p["hash"]:
                refuse("changed", "What you confirmed is not what was previewed.")
            # Idempotency comes before staleness: a retry after a fill must find its order.
            if pid in self.orders and "idempotency" not in disabled:
                self.log.add("replayed", role, {"preview_id": pid})
                return {**self.orders[pid], "replayed": True}
            if not p["allowed"]:
                refuse("blocked", "This preview failed a risk check.")
            if "stale_quote" not in disabled:
                if self.clock() > entry["expires"]:
                    refuse("expired", "The preview expired. Ask again for a fresh one.")
                if p["quote"]["version"] != self.market.version:
                    refuse("market_moved", "The price moved since this preview. Ask again.")
                if p["account"]["version"] != self.account.version:
                    refuse("account_changed", "Your account changed since this preview.")
            self.log.add("confirmed", role, {"preview_id": pid, "hash": p["hash"]})
            o = p["order"]
            n = sum(1 for e in self.log.entries if e["kind"] == "order") + 1
            record = {"order_id": f"ORD-{1000 + n}", "preview_id": pid, **o,
                      "price": p["price"], "notional": p["notional"],
                      "status": "filled" if p["marketable"] else "working",
                      "reserved": 0}
            if p["marketable"]:
                sign = 1 if o["side"] == "buy" else -1
                held = self.account.positions.get(o["symbol"], 0)
                self.account.positions[o["symbol"]] = held + sign * o["qty"]
                self.account.cash -= sign * p["notional"]
            else:
                record["reserved"] = p["buying_power_before"] - p["buying_power_after"]
                self.account.reserved += record["reserved"]
            self.account.version += 1
            self.orders[pid] = record
            self.log.add("order", role, record)
            return {**record, "replayed": False}

    def cancel(self, pid: str, role: str) -> dict:
        with self.lock:
            if role != "trader":
                raise Refused("not_allowed", "A read-only user cannot cancel orders.")
            o = self.orders.get(pid)
            if not o:
                raise Refused("unknown_order", "No such order.")
            if o["status"] == "cancelled":
                return o
            if o["status"] != "working":
                raise Refused("already_filled",
                              "A filled order cannot be cancelled. Preview the opposite trade.")
            o["status"] = "cancelled"
            self.account.reserved -= o["reserved"]
            self.account.version += 1
            self.log.add("cancelled", role, {"preview_id": pid, "order_id": o["order_id"]})
            return o

    def state(self) -> dict:
        with self.lock:
            a = self.account.snapshot()
            return {"cash": a["cash"], "buying_power": preview.buying_power(a),
                    "positions": a["positions"], "orders": list(self.orders.values()),
                    "feed_down": self.feed_down, "market_version": self.market.version,
                    "quotes": [self.market.quote(s) for s in ("NOVA", "KITE", "ORBX", "NOVA45C")]}


def step(tool: str, detail: str, ok: bool = True, **extra) -> dict:
    return {"type": "step", "tool": tool, "detail": detail, "ok": ok, **extra}
