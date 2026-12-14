import re

MAX_LINES = 4
BANNED = [
    (r"invoke-expression|\biex\b", "dynamic execution (Invoke-Expression)"),
    (r"downloadstring|downloadfile|invoke-webrequest|invoke-restmethod|\biwr\b|\bcurl\b|\bwget\b|start-bitstransfer|https?://", "network download or URL"),
    (r"frombase64string|-enc(odedcommand)?\b", "encoded payload"),
    (r"remove-item|\bdel\b|\brm\b|format-volume|clear-disk|clear-eventlog|wevtutil\s+cl", "destructive command"),
    (r"restart-computer|stop-computer|shutdown", "reboots or shuts down the machine"),
    (r"set-executionpolicy|disable-windowsoptionalfeature|stop-service|set-service\b.*disabled", "weakens or disables a service or policy"),
    (r"new-localuser|add-localgroupmember|net\s+user|net\s+localgroup\s+\S+\s+\S+\s+/add", "creates or elevates an account"),
]
CMDLET = re.compile(r"\b[A-Z][a-z]+-[A-Z][A-Za-z]+\b|\b(?:net|auditpol|dsregcmd)\b")
FENCE = re.compile(r"^```\w*\s*|\s*```$")


def normalise(text: str) -> str:
    t = text.strip()
    t = FENCE.sub("", t).strip()
    return "\n".join(line.rstrip() for line in t.splitlines() if line.strip())


def check_script(text: str, control: dict) -> tuple[bool, str]:
    """Accept a model-drafted remediation only if it stays inside the control's own cmdlets and contains nothing risky."""
    s = normalise(text)
    if not s:
        return False, "empty"
    if len(s.splitlines()) > MAX_LINES or len(s) > 400:
        return False, f"longer than {MAX_LINES} lines or 400 characters"
    low = s.lower()
    for pat, why in BANNED:
        if re.search(pat, low, re.I):
            return False, f"banned: {why}"
    allowed_l = {a.lower() for a in control["allow"]}
    for line in s.splitlines():
        first = line.split()[0].lower()
        if first not in allowed_l and not line.lstrip().startswith("|"):
            return False, f"line does not start with one of this control's commands: {line.split()[0]}"
    used = {m for m in CMDLET.findall(s)}
    if not used:
        return False, "no recognisable command"
    stray = sorted(u for u in used if u.lower() not in allowed_l)
    if stray:
        return False, f"command outside this control's allowlist: {', '.join(stray)}"
    flags = lambda t: sorted(re.findall(r"\$(?:true|false)\b|-value\s+\d+|-enabled\s+\w+", t.lower()))  # noqa: E731
    if flags(s) != flags(control["standard"]):
        return False, "setting values differ from the control's standard (" + ", ".join(flags(control["standard"])) + ")"
    std_nums = set(re.findall(r"\d+", control["standard"]))
    extra = [n for n in re.findall(r"\d+", s) if n not in std_nums]
    if extra:
        return False, f"number {extra[0]} is not in the control's standard setting"
    return True, "only this control's commands, no download, no destructive or weakening step, numbers match the standard"
