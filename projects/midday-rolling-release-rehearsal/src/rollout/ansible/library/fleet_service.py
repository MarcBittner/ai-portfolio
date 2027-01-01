#!/usr/bin/python
"""Start, stop or look at one server process, the part systemd plays on a real machine."""

from pathlib import Path

from ansible.module_utils.basic import AnsibleModule
from ansible.module_utils.fleet import running_release, start, stop


def main():
    module = AnsibleModule(argument_spec={
        "root": {"required": True}, "state": {"required": True, "choices": ["started", "stopped"]},
        "name": {"default": ""}, "port": {"type": "int", "default": 0}, "script": {"default": ""},
    })
    p = module.params
    if p["state"] == "stopped":
        module.exit_json(changed=stop(p["root"]))
    if running_release(p["root"]) == Path(p["root"], "release.json").read_text():
        module.exit_json(changed=False)
    stop(p["root"])
    start(p["root"], p["port"], p["name"], p["script"])
    module.exit_json(changed=True)


if __name__ == "__main__":
    main()
