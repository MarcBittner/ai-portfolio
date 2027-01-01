"""Every price here is assumed, chosen to be easy to replace. None is a quote from a supplier.

cost of one session = (server seconds paid for / 3600 * SERVER_USD_PER_HOUR
                       + served * model tokens at the token prices
                       + served * TALK_SECONDS / 60 * MEDIA_USD_PER_MINUTE) / served
"""

SERVER_USD_PER_HOUR = 1.20  # one server with 50 places
MODEL_USD_PER_MTOK_IN = 3.00
MODEL_USD_PER_MTOK_OUT = 15.00
TOKENS_IN = 450  # one reading of a short conversation
TOKENS_OUT = 80
MEDIA_USD_PER_MINUTE = 0.03  # speech, video and vision while the person talks
TALK_SECONDS = 15


def cost(server_seconds: float, served: int) -> dict:
    servers = server_seconds / 3600 * SERVER_USD_PER_HOUR
    model = served * (TOKENS_IN * MODEL_USD_PER_MTOK_IN + TOKENS_OUT * MODEL_USD_PER_MTOK_OUT) / 1e6
    media = served * TALK_SECONDS / 60 * MEDIA_USD_PER_MINUTE
    return {"servers_usd": servers, "model_usd": model, "media_usd": media,
            "per_session": (servers + model + media) / max(served, 1), "server_seconds": server_seconds}
