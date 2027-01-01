#!/usr/bin/python
"""End the program of one Compose project. In check mode it only says what it would end."""

import json
from pathlib import Path

from ansible.module_utils.basic import AnsibleModule

from dupfix import host


def main():
    module = AnsibleModule(
        argument_spec={"server_dir": {"required": True, "type": "path"},
                       "project": {"required": True}, "service": {"required": True}},
        supports_check_mode=True,
    )
    server, project, service = (module.params[k] for k in ("server_dir", "project", "service"))
    if module.check_mode:
        path = Path(server, "run", f"{project}.{service}.json")
        running = path.exists() and host.alive(json.loads(path.read_text())["pid"], server)
        module.exit_json(changed=running, project=project)
    module.exit_json(changed=host.stop(server, project, service), project=project)


if __name__ == "__main__":
    main()
