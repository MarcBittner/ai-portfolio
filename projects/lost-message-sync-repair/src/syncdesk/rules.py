"""Three-way merge of one job: what both sides last agreed on, and what each side says now."""

from dataclasses import dataclass, field

FIELDS = ("title", "priority", "status", "due")


@dataclass
class Merge:
    to_old: dict = field(default_factory=dict)
    to_tracker: dict = field(default_factory=dict)
    conflicts: dict = field(default_factory=dict)  # field -> (tracker value, old value)
    agreed: dict = field(default_factory=dict)


def merge(agreed: dict, tracker: dict, old: dict) -> Merge:
    result = Merge(agreed=dict(agreed))
    for name in FIELDS:
        base, new, legacy = agreed[name], tracker[name], old[name]
        if new == legacy:
            result.agreed[name] = new
        elif legacy == base:
            result.to_old[name] = new
        elif new == base:
            result.to_tracker[name] = legacy
        else:
            result.conflicts[name] = (new, legacy)
    return result
