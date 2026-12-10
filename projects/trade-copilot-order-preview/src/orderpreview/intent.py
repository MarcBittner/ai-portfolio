"""Turn a sentence into an order. A model may propose; `ground` decides whether to believe it."""

import json
import re

from . import llm
from .market import INSTRUMENTS

SYSTEM = (
    "Extract one trade order from the message. Reply with JSON only: "
    '{"side":"buy|sell","qty":<integer>,"symbol":"<ticker>","limit_price":<dollars or null>}. '
    "Tickers: NOVA (Nova Grid), KITE (Kite Freight), ORBX (Orbital Biotech), "
    "HLTD (Halted Holdings), NOVA45C (the NOVA 45 call)."
)
BUY = r"\b(buy|buying|purchase|pick up|grab|add)\b"
SELL = r"\b(sell|selling|dump|unload|trim|exit)\b"
NAMES = {
    "NOVA45C": r"\bnova45c\b|\bnova\s+45\s+calls?\b",
    "NOVA": r"\bnova\b",
    "KITE": r"\bkite\b",
    "ORBX": r"\borbx\b|\borbital\b",
    "HLTD": r"\bhltd\b|\bhalted holdings\b",
}
PRICE = r"(?:\blimit(?:ed)?(?:\s+(?:of|at|price))?|\bat|@)\s*\$?(\d+(?:\.\d{1,2})?)\b"


class Unclear(Exception):
    pass


def symbols_in(text: str) -> list[str]:
    t = text.lower()
    found = []
    for sym, pattern in NAMES.items():
        if re.search(pattern, t):
            found.append(sym)
            t = re.sub(pattern, " ", t)
    return found


def numbers_in(text: str) -> list[float]:
    t = re.sub(r"\bnova\s*45\s*c(alls?)?\b", " ", text.lower())
    return [float(n.replace(",", "")) for n in re.findall(r"(?<![\w.])\d[\d,]*(?:\.\d+)?", t)]


def sides_in(text: str) -> set[str]:
    t = text.lower()
    return {s for s, p in (("buy", BUY), ("sell", SELL)) if re.search(p, t)}


def rules(text: str, positions: dict) -> dict:
    sides, syms = sides_in(text), symbols_in(text)
    if len(sides) != 1:
        raise Unclear("Say one thing to do: buy or sell.")
    if len(syms) != 1:
        raise Unclear("Name exactly one instrument (NOVA, KITE, ORBX, HLTD or the NOVA 45 call).")
    side, sym = next(iter(sides)), syms[0]
    t = re.sub(NAMES[sym], " SYM ", text.lower()).replace(",", "")
    limit = None
    m = re.search(PRICE, t)
    if m:
        limit = round(float(m.group(1)) * 100)
        t = t[: m.start()] + " " + t[m.end() :]
    if side == "sell" and re.search(r"\b(all|everything|whole position)\b", t):
        qty = positions.get(sym, 0)
        if not qty:
            raise Unclear(f"You hold no {sym} to sell.")
    else:
        counts = re.findall(r"(?<![\w.$])\d+(?![\w.%])", t)
        if len(counts) != 1:
            raise Unclear(f"How many {sym}? I will not guess a quantity.")
        qty = int(counts[0])
    return order(side, qty, sym, limit)


def order(side: str, qty: int, symbol: str, limit: int | None) -> dict:
    if qty <= 0:
        raise Unclear("Quantity must be a positive whole number.")
    return {"side": side, "qty": qty, "symbol": symbol, "limit_price": limit}


def ground(raw: str, text: str, grounding: bool = True) -> dict:
    """Accept a model proposal only if every field is something the user actually wrote."""
    m = re.search(r"\{.*?\}", raw, re.S)
    if not m:
        raise Unclear("model reply was not JSON")
    try:
        d = json.loads(m.group(0))
        side, sym = str(d["side"]).lower(), str(d["symbol"]).upper()
        qty = d["qty"]
        price = d.get("limit_price")
        price = None if price in (None, "", "null", 0) else float(price)
    except (ValueError, KeyError, TypeError) as e:
        raise Unclear("model reply did not match the schema") from e
    if side not in ("buy", "sell") or sym not in INSTRUMENTS or type(qty) is not int:
        raise Unclear("model reply did not match the schema")
    if grounding:
        if sides_in(text) != {side}:
            raise Unclear(f"model said {side}, the message does not")
        if symbols_in(text) != [sym]:
            raise Unclear(f"model named {sym}, the message does not")
        nums = numbers_in(text)
        if float(qty) not in nums:
            raise Unclear(f"model quantity {qty} is not in the message")
        if price is not None:
            if price not in nums or (nums.count(price) < 2 and price == qty):
                raise Unclear(f"model price {price} is not in the message")
        elif re.search(PRICE, text.lower()):
            raise Unclear("model dropped the limit price")
    return order(side, qty, sym, None if price is None else round(price * 100))


def read(text: str, positions: dict, use_model: bool, visitor: str = "") -> tuple[dict, str, str]:
    """Returns (order, who answered, why the model was not used)."""
    why = "model switched off"
    if use_model:
        try:
            reply = llm.chat(SYSTEM, text, max_tokens=60, visitor=visitor)
            return ground(reply.text, text), reply.source, ""
        except llm.Unavailable as e:
            why = f"model unavailable: {e}"
        except Unclear as e:
            why = f"model answer rejected: {e}"
    return rules(text, positions), "rules parser", why
