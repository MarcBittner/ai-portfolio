"""The papers the plan turns into: an Ansible playbook per wave and a change record."""
import yaml

from .evr import plain
from .parse import kshort
from .rules import Plan, Settings, day


def packages(p: Plan) -> list[str]:
    out = []
    if p.target and p.target not in p.host.kernels:
        k = plain(p.target)
        out.append(f"kernel-{k}")
        if p.host.dkms:
            out.append(f"kernel-devel-matched-{k}")
        elif p.host.kmods:
            out.append(f"kmod-nvidia-{p.host.module_driver}-{kshort(p.target)}")
    return out + p.upgrade


def collect(when: str) -> list[dict]:
    """Run the collector on the host and keep its output beside the playbook."""
    return [
        {"name": f"Collect evidence {when}", "ansible.builtin.script": {"cmd": "collect.sh"},
         "environment": {"HOST_NAME": "{{ inventory_hostname }}"}, "register": "evidence", "changed_when": False},
        {"name": "Save it here", "ansible.builtin.copy":
            {"content": "{{ evidence.stdout }}\n", "dest": f"{{{{ playbook_dir }}}}/{{{{ inventory_hostname }}}}-{when}.txt", "mode": "0600"},
         "delegate_to": "localhost", "become": False},
    ]


def playbook(plans: list[Plan], waves: list[dict]) -> str:
    byname = {p.host.name: p for p in plans}
    plays = []
    for w in waves:
        todo = [byname[n] for n in w["hosts"] if byname[n].verdict == "go"]
        if not todo:
            continue
        patch = {}
        for p in todo:
            patch[p.host.name] = {
                "packages": packages(p),
                "remove": [f"kernel-core-{plain(p.remove_kernel)}"] if p.remove_kernel else [],
                "restart": p.restart,
                "kernel": f"{plain(p.target)}.{p.host.arch}" if p.target else "",
                "old_kernel": f"{p.host.running}.{p.host.arch}",
                "gpu": p.host.has_gpu,
            }
        plays.append({
            "name": f"Wave {w['n']}",
            "hosts": ",".join(patch),
            "become": True,
            "gather_facts": False,
            "max_fail_percentage": 0,
            "tags": [f"wave{w['n']}"],
            "vars": {"patch": patch, "me": "{{ patch[inventory_hostname] }}"},
            "tasks": [{
                "name": "Change the host, and go back to the old kernel if any check fails",
                "block": [
                    {"name": "Make room in /boot", "ansible.builtin.dnf": {"name": "{{ me.remove }}", "state": "absent"},
                     "when": "me.remove | length > 0"},
                    {"name": "Install exactly the planned builds",
                     "ansible.builtin.dnf": {"name": "{{ me.packages }}", "state": "present"},
                     "when": "me.packages | length > 0"},
                    {"name": "Restart services that still hold the old library",
                     "ansible.builtin.systemd_service": {"name": "{{ item }}", "state": "restarted"},
                     "loop": "{{ me.restart }}"},
                    {"name": "Boot the planned kernel next",
                     "ansible.builtin.command": {"argv": ["grubby", "--set-default", "/boot/vmlinuz-{{ me.kernel }}"]},
                     "changed_when": True, "when": "me.kernel | length > 0"},
                    {"name": "Reboot", "ansible.builtin.reboot": {"reboot_timeout": 1800}, "when": "me.kernel | length > 0"},
                    {"name": "Read the running kernel", "ansible.builtin.command": "uname -r", "register": "running",
                     "changed_when": False},
                    {"name": "The planned kernel must be the running one",
                     "ansible.builtin.assert": {"that": ["running.stdout == me.kernel"]}, "when": "me.kernel | length > 0"},
                    {"name": "The GPU driver must answer", "ansible.builtin.command": "nvidia-smi", "changed_when": False,
                     "when": "me.gpu"},
                    *collect("after"),
                ],
                "rescue": [
                    # The reboot below wipes the log that says why the driver failed.
                    *collect("failed"),
                    {"name": "Boot the old kernel next",
                     "ansible.builtin.command": {"argv": ["grubby", "--set-default", "/boot/vmlinuz-{{ me.old_kernel }}"]},
                     "changed_when": True, "when": "me.kernel | length > 0"},
                    {"name": "Reboot into the old kernel", "ansible.builtin.reboot": {"reboot_timeout": 1800},
                     "when": "me.kernel | length > 0"},
                    *collect("rolled-back"),
                    {"name": "Stop the wave", "ansible.builtin.fail": {"msg": "{{ inventory_hostname }} failed. Do not start the next wave."}},
                ],
            }],
        })
    if not plays:
        return "# No wave is left to run.\n"
    head = "# Run one wave at a time: ansible-playbook -i inventory.ini patch.yml --tags wave1\n" \
           "# Keep collect.sh beside this file. Each host leaves HOST-after.txt, or HOST-failed.txt and HOST-rolled-back.txt.\n" \
           "# Paste those into the desk before you start the next tag.\n"
    return head + yaml.safe_dump(plays, sort_keys=False, width=110)


def change_record(plans: list[Plan], waves: list[dict], exc: list[dict], s: Settings) -> str:
    byname = {p.host.name: p for p in plans}
    out = ["CHANGE RECORD", "",
           f"Window: {day(s.start)} {s.start:%H:%M} to {day(s.end)} {s.end:%H:%M}. Next window: {day(s.next)}.", ""]
    out.append("SCOPE, IN ORDER")
    for w in waves:
        out.append(f"Wave {w['n']}, {w['start']:%H:%M} to {w['end']:%H:%M}")
        for n in w["hosts"]:
            p = byname[n]
            state = {"done": "DONE", "failed": "FAILED", "rolled_back": "ROLLED BACK"}.get(p.verdict, "canary" if p.canary else "planned")
            out.append(f"  - {n} ({state}): {'; '.join(p.steps)}. Clears {', '.join(p.clears) or 'nothing'}.")
    if not waves:
        out.append("  No host goes in this window.")
    out += ["", "NOT IN THIS WINDOW"]
    rest = [p for p in plans if p.verdict in ("hold", "later", "decide", "unknown", "rebuild")]
    out += [f"  - {p.host.name} ({'needs a decision' if p.verdict == 'decide' else f'{day(p.later)} {p.later:%H:%M}' if p.later else p.verdict}): {p.reason}" for p in rest] or ["  Nothing."]
    out += ["", "TEST",
            "  Each group of like hosts sends one host first. The rest follow only after collect.sh shows the planned kernel",
            "  running, the GPU driver answering and no service on an old library.",
            "", "BACK-OUT"]
    back = [p for p in plans if p.target and p.wave]
    out += [f"  - {p.host.name}: grubby --set-default /boot/vmlinuz-{p.host.running}.{p.host.arch}, then reboot" for p in back] or ["  No kernel changes."]
    out += ["", "EXCEPTIONS TO SIGN"]
    out += [f"  - {e['host']} {e['cve']}, due {day(e['due'])}: {e['reason']} Next step: {e['milestone']} Compensating control: ______"
            for e in exc] or ["  None."]
    return "\n".join(out) + "\n"
