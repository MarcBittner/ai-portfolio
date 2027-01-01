#!/usr/bin/python
"""Does this server already run the wanted release, and does the balancer send it traffic?"""

from pathlib import Path

from ansible.module_utils.basic import AnsibleModule
from ansible.module_utils.fleet import running_release
from ansible.module_utils.lbapi import state


def main():
    module = AnsibleModule(
        argument_spec={"root": {"required": True}, "url": {"required": True}, "server": {"required": True},
                           "wanted": {"required": True}},
        supports_check_mode=True,
    )
    p = module.params
    wanted = Path(p["wanted"]).read_text()
    inside = state(p["url"])[p["server"]][0]
    installed = Path(p["root"], "release.json").read_text()
    needs = not (inside and installed == wanted and running_release(p["root"]) == wanted)
    module.exit_json(changed=False, needs=needs, inside=inside)


if __name__ == "__main__":
    main()
