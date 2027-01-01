"""Record one whole run as the saved run that is shown when all live sets are taken."""

import json
from pathlib import Path

from . import service, sets

TARGET = Path(__file__).with_name("saved_run.json")


def record():
    states = {}
    for broken in (False, True):
        server_set = sets.ServerSet()
        try:
            def keep(name, server_set=server_set):
                states[name] = service.view(server_set)

            keep("start")
            service.find(server_set)
            keep("found")
            if not broken:
                for rule in service.RULES:
                    service.try_fix(server_set, rule).join()
                    keep(f"tryout:{rule}")
            else:
                service.try_fix(server_set, service.SAFE_RULE).join()
            service.fix(server_set, "first").join()
            if not broken:
                keep("first")
                service.fix(server_set, "others").join()
                keep("others")
                service.fix(server_set, "again").join()
                keep("again")
                service.start_again(server_set)
                keep("restart")
            else:
                service.fix(server_set, "others", break_off=True).join()
                keep("broken")
        finally:
            server_set.close()
    return states


if __name__ == "__main__":
    TARGET.write_text(json.dumps(record(), indent=1, sort_keys=True) + "\n")
