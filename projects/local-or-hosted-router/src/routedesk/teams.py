"""Invented product teams: who has the router gate in their repository, and why the others do not."""
TEAMS = {
    "purchasing": {"name": "Purchasing", "stack": "Python", "uses_gate": True, "weekly_calls": [4, 11, 19, 27, 31, 36], "note": "Added in a week of pairing in their repository."},
    "item-master": {"name": "Item master", "stack": "Python", "uses_gate": True, "weekly_calls": [0, 0, 6, 14, 17, 22], "note": "Copied the Purchasing workflow file unchanged."},
    "vendor-credentialing": {"name": "Vendor credentialing", "stack": "TypeScript", "uses_gate": True, "weekly_calls": [0, 0, 0, 9, 7, 3],
                             "note": "Falling use: their ticket kinds are not in the task set, so every one scores as unmeasured. Next: label 20 of their tickets."},
    "invoicing": {"name": "Invoicing", "stack": "Java, Maven", "uses_gate": False, "weekly_calls": [2, 3, 0, 0, 0, 0],
                  "note": "Tried it and stopped. Java and Maven questions all went to the hosted model, so they saw no saving."},
    "contracts": {"name": "Contracts", "stack": "Java, Maven", "uses_gate": False, "weekly_calls": [0, 0, 0, 0, 0, 0],
                  "note": "Never tried. Their repository allows only actions pinned by commit and reviewed; the review is not booked."},
}
TOKENS = {f"demo-{key}": key for key in TEAMS} | {"demo-platform": "platform"}
