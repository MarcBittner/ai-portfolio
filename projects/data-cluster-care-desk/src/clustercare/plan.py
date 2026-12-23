"""Turn findings into a maintenance plan: ordered steps, an Ansible playbook, a client update."""

import yaml

from . import checks

VARS = {
    "elasticsearch": {"es_url": "https://es.example.internal:9200", "change_id": "chg-001"},
    "redis": {"redis_host": "redis.example.internal", "sentinel_host": "sentinel.example.internal"},
    "kafka": {"bootstrap": "kafka.example.internal:9092", "kube_namespace": "streaming"},
}


def playbook(engine, title, findings):
    tasks = []
    for f in findings:
        tasks.append({"name": f"Confirm precheck: {f.step.title}", "ansible.builtin.pause": {
            "prompt": f"{f.step.precheck} Press enter to continue"}})
        if f.step.by_hand or not f.step.tasks:
            tasks.append({"name": f"Done by hand: {f.step.title}", "ansible.builtin.pause": {
                "prompt": f"{f.step.change} Press enter when done"}})
        tasks.extend(f.step.tasks)
    play = [{"name": f"Maintenance: {title}", "hosts": "localhost", "gather_facts": False,
             "vars": VARS[engine], "tasks": tasks}]
    return yaml.safe_dump(play, sort_keys=False, width=100)


def client_update(client, name, before, after):
    if not before:
        return f"Hello {client} team,\n\nWe checked {name.lower()} and found nothing that needs a change."
    lines = [f"Hello {client} team,", "",
             f"We reviewed {name.lower()} and plan a maintenance window for the following:", ""]
    lines += [f"- {f.title}. {f.risk}" for f in before]
    left = f"{len(after)} item(s) will still need follow-up." if after else "We expect no open items afterwards."
    lines += ["", f"Every step has a check and a way back. {left}", "Please confirm a window that suits you."]
    return "\n".join(lines)


def build(engine, client, name, readings):
    before = checks.run(engine, readings)
    changed = readings.model_dump()
    for f in before:
        changed |= f.fix
    after = checks.run(engine, type(readings)(**changed))
    return {
        "steps": [{"n": i + 1, "title": f.step.title, "precheck": f.step.precheck, "change": f.step.change,
                   "verify": f.step.verify, "rollback": f.step.rollback} for i, f in enumerate(before)],
        "playbook": playbook(engine, f"{client}, {name}", before) if before else "",
        "client_update": client_update(client, name, before, after),
        "rehearsal": {"before": len(before), "after": len(after), "open": [f.title for f in after]},
    }
