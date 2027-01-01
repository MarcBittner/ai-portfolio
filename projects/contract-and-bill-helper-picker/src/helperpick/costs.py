"""Prices computed from public list prices and the size of the saved prompts and answers. Nothing here is measured on a cloud."""

import json
from pathlib import Path

PRICES = json.loads((Path(__file__).parent / "data" / "prices.json").read_text())
SEARCH_HOURS = 730
DATABASE_HOURS = 176
# The smallest size is half a vCore, but a second is never billed below a third of its smallest memory in GB.
DATABASE_VCORES = max(0.5, 2.02 / 3)
DATABASE_GB = 1


def price(name):
    return PRICES["meters"][name]["usd"]


def tokens(text):
    """An estimate of four characters to a token; the exact counter of the priced model was not available."""
    return (len(text) + 3) // 4


def fixed(way):
    search = price("search_hour") * SEARCH_HOURS
    if way < 3:
        return search
    return search + DATABASE_HOURS * DATABASE_VCORES * price("sql_vcore_hour") + DATABASE_GB * price("sql_gb_month")


def per_thousand(way, tokens_in, tokens_out, question_tokens):
    model = tokens_in * price("model_in_1m") / 1000 + tokens_out * price("model_out_1m") / 1000
    return model + (question_tokens * price("embedding_1k") if way > 1 else 0)
