"""Model cost for 1,000 requests, from the recorded prompts and answers."""

import json

from . import prompts
from .catalog import requests
from .models import ROUNDS, answers, fill_of

# US dollars per million tokens, in and out (the provider's price page, read 2027-01-02).
PRICES = {"claude-haiku-5-5": (0.10, 0.50), "claude-sonnet-5-6": (2.00, 10.00)}


def tokens(text):
    """An estimate: four characters to a token."""
    return len(text) / 4


def _price(model, prompt, answer):
    price_in, price_out = PRICES[model]
    return (tokens(prompt) * price_in + tokens(json.dumps(answer)) * price_out) / 1_000_000


def per_thousand(sort_model, fill_model):
    total = 0.0
    for round_no in range(1, ROUNDS + 1):
        for req in requests():
            sort = answers(sort_model, round_no)[req["id"]]["sort"]
            total += _price(sort_model, prompts.sort_prompt(req), sort)
            if sort.get("agent") != "none":
                fill = fill_of(sort_model, fill_model, round_no, req["id"])
                total += _price(fill_model, prompts.fill_prompt(req, sort["agent"]), fill)
    return 1000 * total / (ROUNDS * len(requests()))
