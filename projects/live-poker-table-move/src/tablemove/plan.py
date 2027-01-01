"""Which tables move: as few as possible, and only to servers that stay under the limit themselves."""

LIMIT = 0.75


class NoRoom(Exception):
    def __str__(self):
        return "Not enough room: start one more server first."


def plan(tables, coming, service, limit=LIMIT):
    """Choose the moves for the next half hour.

    tables: {table: (server, clicks per second when answered at once)}
    coming: {server: clicks per second from tables still to open there}
    service: seconds one click takes a server
    Returns ([(table, from, to)], share of each server's strength before, and after).
    """
    servers = sorted({server for server, _ in tables.values()} | set(coming))
    load = {s: coming.get(s, 0.0) * service for s in servers}
    for server, pace in tables.values():
        load[server] += pace * service
    before = dict(load)
    slow = max(servers, key=lambda s: load[s])
    moves = []
    # Liveliest first, so that the fewest tables move.
    candidates = sorted((t for t, (s, _) in tables.items() if s == slow), key=lambda t: (-tables[t][1], t))
    others = [s for s in servers if s != slow]
    while load[slow] > limit:
        for table in candidates:
            share = tables[table][1] * service
            target = min(others, key=lambda s: (load[s], s), default=None)
            if target is not None and load[target] + share <= limit:
                candidates.remove(table)
                load[slow] -= share
                load[target] += share
                moves.append((table, slow, target))
                break
        else:
            raise NoRoom()
    return moves, before, load
