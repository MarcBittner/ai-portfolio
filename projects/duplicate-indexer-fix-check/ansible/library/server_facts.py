#!/usr/bin/python
"""Read one server: programs, data folders, Compose folders, memory and disk. Changes nothing."""

from ansible.module_utils.basic import AnsibleModule

from dupfix import host


def main():
    module = AnsibleModule(argument_spec={"server_dir": {"required": True, "type": "path"}},
                           supports_check_mode=True)
    module.exit_json(changed=False, **host.facts(module.params["server_dir"]))


if __name__ == "__main__":
    main()
