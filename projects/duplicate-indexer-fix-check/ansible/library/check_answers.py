#!/usr/bin/python
"""Fail the server unless every network that apps asked before is still answered, and memory is enough."""

import time

from ansible.module_utils.basic import AnsibleModule

from dupfix import host, indexer


def main():
    module = AnsibleModule(
        argument_spec={"server_dir": {"required": True, "type": "path"},
                       "before": {"required": True, "type": "list", "elements": "dict"}},
        supports_check_mode=True,
    )
    server = module.params["server_dir"]
    served = {c["network"] for c in module.params["before"] if c["asked_lately"]}
    time.sleep(indexer.WINDOW + 0.3)  # requests from before the change have aged out
    running = host.programs(server)
    now = {c["network"] for c in running if c["asked_lately"]}
    memory = host.memory(server, running)
    if served - now:
        module.fail_json(msg=f"apps asking the {' and '.join(sorted(served - now))} network get no answer",
                         unanswered=sorted(served - now))
    if memory["low"]:
        module.fail_json(msg=f"still short of memory: {memory['available']} MB available")
    module.exit_json(changed=False, answered=sorted(now), available=memory["available"])


if __name__ == "__main__":
    main()
