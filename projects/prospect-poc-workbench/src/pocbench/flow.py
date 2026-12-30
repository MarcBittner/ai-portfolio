"""Workflow rules: when an event happens, if the person matches the filter, do the actions."""

from pocbench import query

TRIGGERS = {"hired": "Person hired", "moved": "Person changes department", "left": "Person leaves"}

# action -> (label, how a prospect gets it)
ACTIONS = {
    "create_email": ("Create the email account", "built in"),
    "add_payroll": ("Add to payroll", "built in"),
    "order_laptop": ("Order a laptop", "built in"),
    "grant_crm": ("Give CRM access", "ready-made connector"),
    "notify_manager": ("Message the manager", "ready-made connector"),
    "revoke_access": ("Remove all access", "built in"),
    "post_ledger": ("Post to the old finance system", "custom API call"),
}


def evaluate(db, rule, event, employee_id):
    if rule["trigger"] != event:
        return {"matched": False, "why": f"the rule waits for '{rule['trigger']}', the event is '{event}'",
                "actions": []}
    _, _, found = query.run(db, rule["filter"], employee_id)
    if not found:
        return {"matched": False, "why": "the person does not match the filter", "actions": []}
    return {"matched": True, "why": "trigger and filter both match",
            "actions": [{"action": a, "label": ACTIONS[a][0], "how": ACTIONS[a][1]} for a in rule["actions"]]}
