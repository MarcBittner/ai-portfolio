"""Every sample message with no fixes, each of its feed's fixes alone, and all of them."""

import json

from .data import FEEDS, FIXES


def cases() -> list[dict]:
    out = []
    for feed in FEEDS:
        fixes = [k for k, v in FIXES.items() if v["feed"] == feed["id"]]
        for message in feed["messages"]:
            for chosen in ([], *([f] for f in fixes), fixes):
                out.append({"id": f"{message['id']}:{'+'.join(chosen)}", "transform": feed["transform"],
                            "message": message["source"], "fixes": chosen})
    return out


if __name__ == "__main__":
    print(json.dumps(cases()))
