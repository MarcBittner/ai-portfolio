"""Finds the first cause in a log, says who owns it, and takes credentials out of any text."""
import re

SECRET = re.compile(
    r"(?P<lead>(?i:(?:password|passwd|pwd|secret|accountkey|sharedaccesskey|api[-_ ]?key|token|\bsig|signature)"
    r"\"?\s*(?:=|:|\bis\b)\s*))(?:\"[^\"\n]+\"|'[^'\n]+'|[^;\n\",]+|\S+)"
    r"|(?P<lead2>(?i:bearer|authorization\"?\s*:\s*\"?basic)\s+)[\w.~+/=-]{8,}"
    r"|(?P<lead3>(?<=\s)(?:-P|(?i:--?(?:password|token|api-?key)))\s+)(?:\"[^\"\n]+\"|[^\s-]\S*(?=\s+-|\s*$))"
    r"|(?P<lead4>://[^\s:/@]{0,200}:)[^\s@]{1,200}(?=@)"
    r"|(?P<lead5>\b)API-[A-Z0-9]{12,}", re.MULTILINE)

# pattern, team ("" = you), run it again, what it means
SIGNS = [
    (r"Msg 1205\b|deadlock", "", True, "Two sessions blocked each other and yours was stopped. Its transaction was undone."),
    (r"Msg 1222\b|Lock request time ?out", "", True, "Another session held a lock on the table. The statement changed nothing."),
    (r"Rows were detected\. The schema update is terminating", "DBA", False,
     "The script stopped itself because a column it wants to drop still holds data."),
    (r"Msg (?:1505|2601|2627)\b|duplicate key", "DBA", False,
     "The data breaks a unique key. Running it again gives the same error. Somebody who owns the data has to decide."),
    (r"Msg (?:2705|2714)\b|already an object named", "DBA", False,
     "Part of this script has run before. A saved script does not know where it stopped, so do not start it over."),
    (r"Msg (?:547|515)\b", "DBA", False, "The data breaks a rule of the table."),
    (r"\b18456\b|Login failed for user", "DBA", False,
     "The deployment account was refused. Do not try another account and do not ask for a password in chat."),
    (r"Msg 9002\b|transaction log for database .{0,200} is full", "DBA", False, "The transaction log has no room."),
    (r"Msg (?:1105|1101)\b|Could not allocate space", "DBA", False, "The database file has no room."),
    (r"Msg (?:229|262)\b|permission was denied", "DBA", False, "The deployment account lacks a right."),
    (r"Msg (?:207|208|102|156|2812)\b|Invalid (?:column|object) name", "Dev Support", False,
     "The script does not fit this database. The package needs a change, which is a new release."),
    (r"Check failed:", "Dev Support", False, "The deployment ran, and the application's data is not as it should be."),
    ((r"network-related or instance-specific|network path was not found|No route to host|Error: (?:53|10060)\b|"
     r"connection timed out|name resolution"), "Networking", False, "One machine cannot reach another."),
    (r"ACCESS_REFUSED|BrokerUnreachable|NOT_ALLOWED - vhost", "Dev Support", False,
     "The application cannot use its message queue. Compare QueueVirtualHost with the tenant's variables first."),
    (r"ImagePullBackOff|ErrImagePull", "EA", False, "The cluster cannot get the container image."),
    (r"OOMKilled|Insufficient (?:cpu|memory)|FailedScheduling", "EA", False, "The cluster has no room for the pod."),
    (r"CrashLoopBackOff|Unhandled exception", "Dev Support", False, "The application starts and stops again."),
    (r"Msg -2\b|Timeout expired|Execution Timeout", "DBA", False,
     "The statement ran out of time. Look at what it already changed before anything is run again."),
]
SIGNS = [(re.compile(f"(?i){rx}"), *rest) for rx, *rest in SIGNS]
UNKNOWN = "No known sign in this text. Do not guess: escalate with the whole log."


def redact(text: str) -> tuple[str, int]:
    hits = 0

    def cut(m):
        nonlocal hits
        hits += 1
        return next((v for k, v in m.groupdict().items() if k.startswith("lead") and v is not None), "") + "[removed]"
    return SECRET.sub(cut, text), hits


def read_log(text: str) -> dict:
    """The earliest line with a known sign counts. Later lines are often only its effects."""
    lines = text.split("\n")
    for n, line in enumerate(lines, 1):
        for rx, team, again, means in SIGNS:
            if rx.search(line):
                return {"known": True, "team": team, "again": again, "means": means, "line": line.strip(), "at": n}
    first = next((x.strip() for x in lines if x.strip()), "")
    return {"known": False, "team": "Dev Support", "again": False, "means": UNKNOWN, "line": first, "at": 1}
