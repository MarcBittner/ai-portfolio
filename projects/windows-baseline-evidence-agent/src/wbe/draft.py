SYSTEM = ("You write Windows remediation for a security engineer. Reply with only PowerShell: one to three lines, "
          "no explanation, no code fence. Use only the setting named in the task.")


def build_prompt(c: dict, f: dict) -> tuple[str, str]:
    return SYSTEM, (f"Control {c['id']}: {c['title']}.\nObserved: {f['observed']}.\n"
                    f"Standard fix for reference: {c['standard']}\nYour PowerShell:")
