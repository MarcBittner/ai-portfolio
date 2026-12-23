"""Who sees which column. The column tags live in the dbt schema file."""

ROLES = {
    "analyst": {"label": "Data analyst", "sees": {"none", "quasi", "health"}},
    "pharmacist": {"label": "Care pharmacist", "sees": {"none", "quasi", "health", "identifier"}},
    "ml": {"label": "ML engineer", "sees": {"none", "health"}},
}


def mask(rows: list[dict], tags: dict[str, str], role: str) -> tuple[list[dict], list[str]]:
    sees = ROLES[role]["sees"]
    hidden = [c for c in (rows[0] if rows else []) if tags.get(c, "identifier") not in sees]
    return [{k: ("masked" if k in hidden else v) for k, v in r.items()} for r in rows], hidden
