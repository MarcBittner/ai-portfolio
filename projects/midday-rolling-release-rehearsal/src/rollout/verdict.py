"""Say in plain words what a run showed. Every number here is taken from the run."""

from . import lab

CAUSES = {
    "NewVersionErrorRate": "the new version fails more than the old one, over the limit",
    "MemoryGrowing": "memory on the new servers keeps growing",
}


def count(number, word):
    return f"{number:,} {word}{'' if number == 1 else 's'}"


def verdict(result):
    settings, failure = result["settings"], result["failure"]
    failed = f"{result['failed']:,} of {count(result['requests'], 'request')} failed"
    if failure:
        back = f"{count(result['rolled_back'], 'server')} rolled back"
        if failure["kind"] == "time":
            return _say(False, f"No. Stopped by the {lab.TIME_LIMIT} s time limit", f"{back}. {failed}.")
        if failure["kind"] == "not_enough":
            new = next(g["new_requests"] for g in result["gates"] if g["verdict"] == "not_enough")
            why = "not enough traffic to tell"
            more = f" The new version answered {new} requests while watched and {lab.LEAST} are needed."
        else:
            more = ""
            if failure["kind"] == "fail":
                why = "; ".join(CAUSES[a] for a in failure["alerts"])
            elif failure["kind"] == "health":
                why = "the new version did not answer its health check"
            else:
                why = "a playbook task failed"
        head = f"No. Stopped at batch {failure['batch']} of {result['batches']}: {why}"
        return _say(False, head, f"{back}. {failed}.{more}")
    if not result["changed"]:
        return _say(True, f"Nothing changed: all 8 servers already run {lab.NEW}",
                    f"The playbook found nothing to do and restarted no server. {failed}.")
    if "MemoryGrowing" in result["after_alerts"]:
        return _say(False, f"No. It shipped, then memory kept growing: a {settings['watch']} s watch is too short",
                    f"Every batch passed, and the memory alert fired afterwards. The leak is now on live servers. "
                    f"{failed}. Watch each batch for 15 s and roll out again.")
    if result["failed"] and result["new_errors"]:
        return _say(False, f"No. It shipped, and {failed}",
                    f"The limit of {settings['limit']} points let a faulty release through every gate.")
    if result["unserved"]:
        return _say(False, f"No. It shipped, but {failed}",
                    "Every server was out of the balancer at the same moment, so requests had nowhere to go.")
    if result["failed"]:
        return _say(False, f"No. It shipped, but {failed}",
                    f"Requests in flight were cut off when servers stopped: the drain of {settings['drain']} s "
                    "is too short.")
    return _say(True, f"Yes. All 8 servers run {lab.NEW} and no request failed",
                f"0 of {count(result['requests'], 'request')} failed.")


def _say(ok, headline, detail):
    return {"ok": ok, "headline": headline, "detail": detail}
