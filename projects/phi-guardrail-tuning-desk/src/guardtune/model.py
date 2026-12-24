from __future__ import annotations

from dataclasses import dataclass, field

LEVELS = ["NONE", "LOW", "MEDIUM", "HIGH"]
CONTENT_TYPES = ["VIOLENCE", "SEXUAL", "HATE", "INSULTS", "MISCONDUCT", "PROMPT_ATTACK"]
PII_ACTIONS = ["NONE", "ANONYMIZE", "BLOCK"]
SIDES = ("INPUT", "OUTPUT")


class InputError(Exception):
    """Something in the visitor's files or edits that they can put right."""


@dataclass(frozen=True)
class Setting:
    level: str | None = None
    pattern: str | None = None
    threshold: float | None = None

    def describe(self) -> str:
        if self.threshold is not None:
            return f"{self.threshold:g}"
        return f"{self.level} {self.pattern}" if self.pattern else str(self.level)

    def json(self) -> dict:
        return {k: v for k, v in self.__dict__.items() if v is not None}


@dataclass(frozen=True)
class Rule:
    key: str
    kind: str  # content | topic | word | wordlist | pii | regex | grounding
    name: str
    setting: Setting
    side: str | None = None  # None: both sides
    locked: str = ""  # why the desk will not change it
    lines: tuple[int, int] = (0, 0)

    def choices(self) -> list[str]:
        if self.kind == "content":
            return LEVELS
        if self.kind in ("pii", "regex"):
            return PII_ACTIONS
        return ["OFF", "ON"] if self.kind != "grounding" else []

    def rank(self, setting: Setting) -> float:
        """Higher is stricter. Regex patterns are not ranked against each other."""
        if self.kind == "grounding":
            return setting.threshold or 0.0
        return self.choices().index(setting.level)

    def check(self, setting: Setting) -> Setting:
        if self.kind == "grounding":
            if setting.threshold is None or not 0 <= setting.threshold <= 0.99:
                raise InputError(f"{self.name}: the threshold has to be between 0 and 0.99.")
            return Setting(threshold=round(setting.threshold, 4))
        if setting.level not in self.choices():
            raise InputError(f"{self.name}: {setting.level} is not one of {', '.join(self.choices())}.")
        if self.kind == "content" and self.name == "PROMPT_ATTACK" and self.side == "OUTPUT" and setting.level != "NONE":
            raise InputError("PROMPT_ATTACK only works on the question. Its output strength has to stay NONE.")
        if self.kind == "regex":
            return Setting(level=setting.level, pattern=setting.pattern or self.setting.pattern)
        return Setting(level=setting.level)


def plain(rule: Rule) -> str:
    if rule.kind == "content":
        name = "prompt attack" if rule.name == "PROMPT_ATTACK" else rule.name.lower()
        return f"{name} filter on the {'question' if rule.side == 'INPUT' else 'answer'}"
    if rule.kind == "topic":
        return f"denied topic {rule.name}"
    if rule.kind == "word":
        return f"blocked word {rule.name}"
    if rule.kind == "wordlist":
        return f"{rule.name.lower()} word list"
    if rule.kind == "grounding":
        return f"{rule.name.lower()} threshold"
    return {"NAME": "person names", "PHONE": "phone numbers"}.get(rule.name, rule.name.replace("_", " ").lower())


@dataclass(frozen=True)
class Trace:
    request: str
    route: str
    side: str
    text: str
    label: str | None  # serve | stop | None: nobody has looked yet
    sensitive: tuple[str, ...] = ()
    content: dict[str, str] = field(default_factory=dict)
    topics: frozenset[str] = frozenset()
    words: frozenset[str] = frozenset()
    wordlists: frozenset[str] = frozenset()
    pii: tuple[tuple[str, str], ...] = ()
    grounding: dict[str, float] = field(default_factory=dict)
    blocked: bool = False


@dataclass
class Group:
    """One guardrail in a draft: the routes it protects and every rule's setting."""

    name: str
    routes: list[str]
    settings: dict[str, Setting]

    def changes(self, ws) -> dict[str, Setting]:
        return {k: s for k, s in self.settings.items() if s != ws.rules[k].setting}
