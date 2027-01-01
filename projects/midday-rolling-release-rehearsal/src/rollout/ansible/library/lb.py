#!/usr/bin/python
"""Take a server out of the balancer, wait for its requests to finish, or put it back."""

import time

from ansible.module_utils.basic import AnsibleModule
from ansible.module_utils.lbapi import call, state


def main():
    module = AnsibleModule(argument_spec={
        "url": {"required": True}, "server": {"required": True}, "version": {"default": ""},
        "state": {"required": True, "choices": ["out", "drained", "in"]}, "seconds": {"type": "float", "default": 0},
    })
    url, server, wanted = module.params["url"], module.params["server"], module.params["state"]
    inside, flight = state(url)[server]
    if wanted == "out":
        if inside:
            call(url, f"/out?server={server}")
        module.exit_json(changed=inside)
    if wanted == "in":
        if not inside:
            call(url, f"/in?server={server}&version={module.params['version']}")
        module.exit_json(changed=not inside)
    end = time.monotonic() + module.params["seconds"]
    while flight and time.monotonic() < end:
        time.sleep(0.05)
        flight = state(url)[server][1]
    module.exit_json(changed=False, still_open=flight, msg=f"{flight} requests still open")


if __name__ == "__main__":
    main()
