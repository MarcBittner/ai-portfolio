"""Judges one run from its event record alone. It shares no code with the routers or the store.

An interpreter and a caller are "together" from the moment a router takes the caller (claimed),
rings (rang) or connects (connected) the two, until the record says they are apart again.
"""

APART = ("expired", "declined", "cancelled", "talk_end")
GRACE = 3.0  # seconds of the rush after which something that should have been picked up counts as dropped


def check(events):
    lang_of, arrived, speaks, on_duty = {}, {}, {}, set()
    together = {}  # (caller, interpreter) -> when the current hold ends, None once they talk
    declined, hung_up, answered, gave_up = set(), set(), {}, {}
    free_since = {}
    stopped, release_gap = {}, 0.0
    twice, interp_double, lost_place = set(), set(), set()
    end = 0.0

    def busy(interp):
        return any(i == interp for _, i in together)

    def waiting(caller):
        return (caller not in answered and caller not in gave_up and caller not in hung_up
                and not any(c == caller for c, _ in together))

    for e in events:
        kind, t, caller, interp = e["kind"], e["t"], e.get("caller"), e.get("interp")
        end = max(end, t)
        if kind == "interp_on":
            speaks[interp] = set(e["note"].split(","))
            on_duty.add(interp)
            free_since[interp] = t
        elif kind == "interp_off":
            on_duty.discard(interp)
        elif kind == "arrived":
            lang_of[caller] = e["note"]
            arrived[caller] = t
        elif kind in ("claimed", "rang", "connected", "took_over"):
            if any(c == caller and i != interp for c, i in together):
                twice.add(caller)
            if any(i == interp and c != caller for c, i in together):
                interp_double.add(interp)
            if kind == "claimed" and caller in arrived:
                for other, since in arrived.items():
                    if (other != caller and (since, other) < (arrived[caller], caller) and waiting(other)
                            and lang_of[other] in speaks[interp] and (other, interp) not in declined):
                        lost_place.add(other)
            if kind in ("claimed", "took_over"):
                together[caller, interp] = float(e["note"])
            elif kind == "rang":
                together.setdefault((caller, interp), t)
            else:
                together[caller, interp] = None
                answered.setdefault(caller, t)
            if caller in stopped:
                release_gap = max(release_gap, t - stopped.pop(caller))
        elif kind in APART:
            if kind == "declined":
                declined.add((caller, interp))
            if together.pop((caller, interp), 0) != 0:
                free_since[interp] = t
            if caller in stopped and kind == "expired":
                release_gap = max(release_gap, t - stopped.pop(caller))
        elif kind == "hung_up":
            hung_up.add(caller)
        elif kind == "gave_up":
            gave_up[caller] = t
            for pair in [p for p in together if p[0] == caller]:
                del together[pair]
                free_since[pair[1]] = t
        elif kind in ("router_killed", "router_paused"):
            # Only the callers that router had not yet connected.
            holder = {}
            for x in events:
                if x["seq"] >= e["seq"]:
                    break
                if x["kind"] in ("claimed", "took_over"):
                    holder[x["caller"]] = x["who"]
            for (c, _), until in together.items():
                if until is not None and holder.get(c) == e["who"]:
                    stopped.setdefault(c, t)

    lost, still_waiting = set(), set()
    for caller in arrived:
        if caller in answered or caller in gave_up:
            continue
        pairs = [(i, until) for (c, i), until in together.items() if c == caller]
        if any(until is not None and until < end - GRACE for _, until in pairs):
            lost.add(caller)  # held past its time and nobody let go
        elif not pairs and caller not in hung_up and any(
                lang_of[caller] in speaks[i] and not busy(i) and free_since[i] < end - GRACE
                and (caller, i) not in declined for i in on_duty):
            lost.add(caller)  # a free interpreter for them, and nobody took them up
        elif caller in hung_up and not pairs and arrived[caller] < end - GRACE and caller not in gave_up:
            lost.add(caller)  # hung up and never closed
        else:
            still_waiting.add(caller)

    return {
        "came": len(arrived),
        "answered": len(answered),
        "gave_up": len([c for c in gave_up if c not in answered]),
        "waiting": len(still_waiting),
        "lost": len(lost),
        "given_to_two": len(twice),
        "interpreter_given_two": len(interp_double),
        "lost_place": len(lost_place),
        "longest_release": round(release_gap, 2),
    }


def broken(result):
    return any(result[k] for k in ("lost", "given_to_two", "interpreter_given_two", "lost_place"))
