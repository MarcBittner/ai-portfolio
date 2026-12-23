from datetime import date, timedelta


def forecast(tasks: list[dict], depends: dict[str, list[str]], today: date) -> tuple[date, list[str]]:
    """Earliest live date along the dependencies, and the chain of open tasks that sets it."""
    by_key = {t["key"]: t for t in tasks}
    finish: dict[str, int] = {}

    def end(key: str) -> int:
        if key not in finish:
            t = by_key[key]
            if t["done"]:
                finish[key] = 0
            else:
                start = max((end(d) for d in depends.get(key, [])), default=0)
                if t["expected"] and not t["blocked"]:
                    finish[key] = max(start, (t["expected"] - today).days)
                else:
                    finish[key] = start + t["days"]
        return finish[key]

    for key in by_key:
        end(key)
    open_keys = [k for k in by_key if not by_key[k]["done"]]
    if not open_keys:
        return today, []
    # Ties go to the later task, so the chain reaches the launch decision.
    last = max(reversed(open_keys), key=finish.__getitem__)
    chain = [last]
    while True:
        before = [d for d in depends.get(chain[-1], []) if not by_key[d]["done"]]
        if not before:
            break
        longest = max(before, key=finish.__getitem__)
        own = by_key[chain[-1]]
        # An outside date later than its predecessors stands on its own.
        if own["expected"] and not own["blocked"] and finish[longest] < finish[chain[-1]]:
            break
        chain.append(longest)
    return today + timedelta(days=finish[last]), chain[::-1]


def waiting_on(key: str, tasks: list[dict], depends: dict[str, list[str]]) -> list[str]:
    done = {t["key"] for t in tasks if t["done"]}
    return [d for d in depends.get(key, []) if d not in done]
