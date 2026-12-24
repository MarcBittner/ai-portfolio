"""The detection rule: a set of switches the scanner obeys. Nothing in it is code, so a model may propose one."""
import ast
from dataclasses import dataclass


@dataclass(frozen=True)
class Change:
    id: str
    group: str
    label: str
    why: str


CHANGES = [
    Change("docs.get", "reads", "docs.get", "Documents hold customer text."),
    Change("mail.thread", "reads", "mail.thread", "The same service identity also opens mail threads."),
    Change("calendar.event", "reads", "calendar.event", "The same service identity also opens calendar events."),
    Change("files.open", "reads", "files.open", "The same service identity also opens files."),
    Change("templates.get", "reads", "templates.get", "Templates are read with the service identity too."),
    Change("variables", "follow", "through variables", "The id is copied or cleaned into a variable before the read."),
    Change("helpers", "follow", "into helper functions", "The read sits in a helper, not in the tool itself."),
    Change("must_stop", "guard", "must be able to stop the read",
           "The access check is called, but its answer is ignored."),
    Change("same_id", "guard", "must check the id that is read", "The access check covers one id, the read uses another."),
    Change("user_identity", "guard", "must check the user, not the agent",
           "The check asks about the agent, which may read everything."),
]
BY_ID = {c.id: c for c in CHANGES}
READS = frozenset(c.id for c in CHANGES if c.group == "reads")
FULL = frozenset(BY_ID)
DRAFT = frozenset({"docs.get"})


def service_reads(source: str) -> set[str]:
    found = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Call):
            parts = ast.unparse(node.func).split(".")
            if len(parts) == 4 and parts[1] == "service":
                found.add(".".join(parts[2:]))
    return found


def draft_from_fix(before: str, after: str) -> frozenset[str]:
    """The rule a reader of the fix would write first: the read that the fix took away from the service identity."""
    return frozenset((service_reads(before) - service_reads(after)) & READS)
