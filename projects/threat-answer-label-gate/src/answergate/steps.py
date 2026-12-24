"""Response steps that both an advisory and an answer can name in their own words."""

import re

_HUNT = r"(?:look|hunt|search|check|scan|inspect|sweep|review)\w*"
_SECRET = r"(?:credential|password|secret|api key|private key|encryption key|certificate|service account)s?"


def _either(verb: str, thing: str, gap: int = 60) -> re.Pattern:
    return re.compile(
        rf"\b{verb}\b[^.;\n]{{0,{gap}}}\b{thing}\b|\b{thing}\b[^.;\n]{{0,20}}"
        rf"\b(?:must|should|need|needs|have|has|ought)\b[^.;\n]{{0,12}}\b{verb}\b",
        re.I,
    )


STEPS: dict[str, tuple[str, re.Pattern]] = {
    "sessions": (
        "End all sessions",
        re.compile(
            _either(r"(?:terminat|kill|clear|invalidat|end|revok|drop|reset|log out|clos)\w*", r"sessions?(?: tokens?)?").pattern
            + r"|\bsession termination\b|\b(?:log|sign|kick) (?:everyone|everybody|(?:all|every) (?:\w+ )?users?) (?:out|off)\b",
            re.I,
        ),
    ),
    "secrets": ("Rotate the credentials", _either(r"(?:rotat|reset|chang|replac|revok|reissu|renew)\w*", _SECRET)),
    "webshell": (
        "Search for web shells",
        _either(_HUNT, r"(?:web ?shells?|(?:new|unexpected|unknown|added) (?:script )?files|web ?root|web folders?)"),
    ),
    "restrict": (
        "Restrict access to the interface",
        _either(
            r"(?:restrict|block|disabl|limit|remov|tak|clos)\w*",
            r"(?:management|admin|administration|internet|public|external) (?:interface|access|exposure|port|portal)s?",
        ),
    ),
    "rebuild": (
        "Rebuild from a clean image",
        re.compile(r"\b(?:rebuild|reimage|re-image|reinstall|factory[- ]reset)\w*\b", re.I),
    ),
    "evidence": (
        "Preserve logs and memory first",
        _either(r"(?:preserv|collect|export|save|captur|keep)\w*", r"(?:logs?|memory|disk images?|forensic\w*)"),
    ),
}

_DENIED_BEFORE = re.compile(
    r"\b(?:no need|not (?:necessary|needed|required)|unnecessary|without (?:having|needing)|(?:do|does|need|should|must)(?: not|n't)|"
    r"(?:can|could|may) skip)\s+(?:(?:to|need|have|bother|also|even|for|you|manually|necessarily)\s+){0,4}$",
    re.I,
)
_DENIED_INSIDE = re.compile(r"\b(?:not|no) need\b|n't need\b|\bnot (?:have to|be)\b", re.I)
_DENIED_AFTER = re.compile(
    r"^[^.;,\n]{0,25}?\b(?:(?:is|are)(?: not|n't) (?:\w+ )?(?:needed|necessary|required)|(?:is|are) (?:unnecessary|optional)|"
    r"can be skipped)\b",
    re.I,
)


def denied(text: str, step: re.Match) -> bool:
    """The sentence tells the reader not to take this step. `Not until` and `not before` only set the order."""
    before, after = text[: step.start()], text[step.end() :]
    if _DENIED_BEFORE.search(before):
        return not re.search(r"\b(?:until|before|unless)\b", after, re.I)
    return bool(_DENIED_INSIDE.search(step[0]) or _DENIED_AFTER.search(after))


ATTACKER_DOES = re.compile(r"\b(?:attackers?|adversar(?:y|ies)|actors?|intruders?|crews?)\b[^.;,\n]*$", re.I)


def named(text: str) -> list[str]:
    return [k for k, (_, pattern) in STEPS.items() if pattern.search(text)]
