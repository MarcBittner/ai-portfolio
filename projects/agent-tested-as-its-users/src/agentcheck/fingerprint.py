"""A sign-off holds for one version of five things. Any other in the live environment is named."""

import hashlib
import json

from . import data

WORDS = {"instructions": "the instructions", "articles": "the articles", "rights": "the rights",
         "testset": "the test questions", "connection": "the account behind the connection"}
RIGHTS = ("units", "head", "roles", "teams", "column_profiles", "people", "shares")
ACCOUNTS = {"builder": "builder", "own": "own", "service": "svc_test"}


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()[:12]


def _account_name(key):
    if key == "own":
        return "each person's own"
    return data.load("world")["people"][key]["name"]


def environment(mode, live=None):
    live = live or {}
    world = data.load("world")
    account = live.get("connection", {}).get(mode, ACCOUNTS[mode])
    return {
        "instructions": _digest(live.get("instructions", data.instructions())),
        "articles": _digest(live.get("articles", data.load("articles"))),
        "rights": _digest({key: live.get(key, world[key]) for key in RIGHTS}),
        "testset": _digest(live.get("testset", data.load("testset"))),
        "connection": _digest([mode, account]),
        "account": _account_name(account),
    }


def line(tested, live):
    differs = [part for part in WORDS if tested[part] != live[part]]
    if not differs:
        return {"same": True, "differs": [], "text": "Live runs the same version that was tested."}
    words = []
    for part in differs:
        word = WORDS[part]
        if part == "connection":
            word += f" (tested: {tested['account']}, live: {live['account']})"
        words.append(word)
    return {"same": False, "differs": differs,
            "text": f"This is not the version that was tested. Different in live: {', '.join(words)}."}
