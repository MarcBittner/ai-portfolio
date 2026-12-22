"""The approved list and the one rule set that both the inventory and the gateway use."""

import re
from dataclasses import asdict, dataclass

PINNED = re.compile(r"(\d{8}|\d{4}-\d{2}-\d{2}|-v\d+:\d+)")
DATA_CLASSES = ("unclassified", "customer confidential", "PHI")
FEATURES = ("tool use", "structured output", "prompt caching", "batch", "streaming")


def is_pinned(model: str) -> bool:
    return bool(PINNED.search(model))


@dataclass
class Entry:
    provider: str
    model: str
    retention_days: int
    baa: bool
    features: list[str]
    decision: str

    def as_dict(self):
        return asdict(self)


def seed() -> list[Entry]:
    return [
        Entry("anthropic", "claude-sonnet-4-5-20250929", 0, True, ["tool use", "prompt caching", "streaming"], "DR-001: main model for safety review. Sample zero-retention terms with a BAA."),
        Entry("anthropic", "claude-haiku-4-5-20251001", 30, False, ["prompt caching", "tool use"], "DR-002: labelling suggestions only. No BAA in the sample terms, so no PHI."),
        Entry("bedrock", "anthropic.claude-3-5-sonnet-20241022-v2:0", 0, True, ["tool use"], "DR-003: eval judge inside our AWS account."),
    ]


def check(entries: list[Entry], provider: str, model: str, data_class: str, features: list[str]) -> list[str]:
    """Reasons this combination is refused. Empty means approved."""
    problems = []
    if model == "unknown":
        return ["The model is chosen at run time, so it cannot be approved."]
    if not is_pinned(model):
        problems.append(f"{model} is a moving alias, not a pinned version.")
    entry = next((e for e in entries if e.provider == provider and e.model == model), None)
    if entry is None:
        return problems + [f"{model} from {provider} is not on the approved list."]
    if data_class == "PHI" and not entry.baa:
        problems.append(f"PHI is being sent and there is no BAA for {provider} {model}.")
    if data_class == "PHI" and entry.retention_days > 0:
        problems.append(f"PHI is kept by the provider for {entry.retention_days} days; the rule for PHI is 0.")
    problems += [f"The feature '{f}' is not approved for this model." for f in features if f not in entry.features]
    return problems


def validate_new(entry: Entry) -> list[str]:
    missing = []
    if not is_pinned(entry.model):
        missing.append("Use a pinned version (a date or version in the model id).")
    if not 0 <= entry.retention_days <= 3650:
        missing.append("Retention days must be between 0 and 3650.")
    if len(entry.decision.strip()) < 20:
        missing.append("Write a decision record of at least 20 characters: who agreed the terms and why.")
    return missing


def as_markdown(entries: list[Entry]) -> str:
    rows = ["# Approved models", "", "| Provider | Model (pinned) | Retention | BAA | Features | Decision record |", "|---|---|---|---|---|---|"]
    for e in entries:
        rows.append(f"| {e.provider} | {e.model} | {e.retention_days} days | {'yes' if e.baa else 'no'} | {', '.join(e.features) or 'none'} | {e.decision.replace('|', '/')} |")
    return "\n".join(rows) + "\n"
