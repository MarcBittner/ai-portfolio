def change_notice(title: str, scope: list[str], impact: list[str], rollback: list[str], confirm: list[str]) -> str:
    out = [f"CHANGE NOTICE: {title}"]
    for head, items in (("Scope", scope), ("Impact", impact), ("Rollback", rollback), ("Confirmation", confirm)):
        out.append(f"\n{head}")
        out.extend(f"- {i}" for i in items)
    return "\n".join(out) + "\n"
