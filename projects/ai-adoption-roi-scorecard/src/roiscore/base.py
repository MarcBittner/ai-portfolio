def finding(rules: dict, rule: str, subject: str, facts: dict, fix: str, blocked: str | None = None, bonus: int = 0) -> dict:
    sev = rules[rule]["severity"]
    return {
        "rule": rule,
        "subject": subject,
        "title": rules[rule]["title"],
        "severity": sev,
        "priority": sev * 10 + bonus,
        "facts": facts,
        "fix": fix,
        "blocked": blocked,
    }
