"""USD per 1M tokens (input, output). List prices; update when vendors change them."""

PRICES: dict[str, tuple[float, float]] = {
    "claude-haiku-4-5-20251001": (1.00, 5.00),
    "gpt-4o-mini": (0.15, 0.60),
}

# Offline, local and :free models bill nothing; the "list" figure re-prices the same
# tokens at this reference model so cost-per-request is still comparable.
REFERENCE_MODEL = "claude-haiku-4-5-20251001"


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    pin, pout = PRICES.get(model, (0.0, 0.0))
    return input_tokens * pin / 1e6 + output_tokens * pout / 1e6


def list_cost_usd(input_tokens: int, output_tokens: int) -> float:
    return cost_usd(REFERENCE_MODEL, input_tokens, output_tokens)
