#!/usr/bin/python
"""List the records of a stopped copy that the copy that stays does not have. Changes nothing."""

from ansible.module_utils.basic import AnsibleModule

from dupfix import host


def main():
    module = AnsibleModule(
        argument_spec={"kept_data": {"required": True, "type": "path"}, "data": {"required": True, "type": "path"}},
        supports_check_mode=True,
    )
    kept, data = module.params["kept_data"], module.params["data"]
    missing = host.missing_records(kept, data)
    module.exit_json(changed=False, missing=missing, records=len(host.block_numbers(data)))


if __name__ == "__main__":
    main()
