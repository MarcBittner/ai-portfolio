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
        _either(r"(?:terminat|kill|clear|invalidat|end|revok|drop|reset|log out|close)\w*", r"sessions?(?: tokens?)?"),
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

DENIED = re.compile(
    r"\bno need to\b|\bnot (?:necessary|needed|required)\b|\bunnecessary\b|\bwithout (?:having|needing) to\b|"
    r"\b(?:do|does|need|should|must)(?: not|n't)\b(?! (?:forget|skip|delay|wait|stop at))|\byou can skip\b",
    re.I,
)

ATTACKER_DOES = re.compile(r"\b(?:attackers?|adversar(?:y|ies)|actors?|intruders?|crews?)\b[^.;,\n]*$", re.I)


def named(text: str) -> list[str]:
    return [k for k, (_, pattern) in STEPS.items() if pattern.search(text)]
