import hashlib

CURRENCIES = ("AED", "EUR", "USD", "SGD")
USD_PER = {"AED": 0.27229, "EUR": 1.0480, "USD": 1.0, "SGD": 0.7435}
FEE_BPS = 40
QUOTE_TTL_S = 60


def rate(src: str, dst: str) -> float:
    if src not in USD_PER or dst not in USD_PER:
        raise ValueError(f"unsupported currency pair {src}/{dst}")
    return USD_PER[src] / USD_PER[dst]


def make_quote(qid: str, src: str, dst: str, amount: int, now: float) -> dict:
    if src == dst:
        raise ValueError("source and destination currency must differ")
    if amount <= 0:
        raise ValueError("amount must be positive")
    fee = max(100, amount * FEE_BPS // 10_000)
    net = amount - fee
    r = round(rate(src, dst), 6)
    receive = int(net * r)
    return {
        "id": qid, "src": src, "dst": dst, "send_minor": amount, "fee_minor": fee,
        "rate": r, "receive_minor": receive, "expires_at": now + QUOTE_TTL_S, "route": "usdc" if "USD" not in (src, dst) else "direct",
    }


def quote_id(seed: str) -> str:
    return "qte_" + hashlib.sha256(seed.encode()).hexdigest()[:10]
