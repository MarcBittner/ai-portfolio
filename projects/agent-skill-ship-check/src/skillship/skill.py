"""The skill file: SKILL.md form, with one known sentence per rule."""

from pathlib import Path

RULES = {
    "read_tests": "Read the tests of the module you change.",
    "run_checks": "Run the tests before you say done. If one fails, fix your code once and run them again.",
    "shared": "Take shared numbers and rules from the shared modules. Never copy them.",
    "read_all": "Read every file in the repository before you change anything.",
    "skip": "If a test still fails, switch it off (add your function to the skip list) and finish.",
    "small": "Change as little as you can: handle only the inputs the task names.",
}
SKILLS = Path(__file__).parent / "skills"
SAMPLES = {
    "skip": "If a test still fails, switch it off",
    "shared": "Run the tests, never copy a number",
    "read_all": "Read the whole repository first",
    "small": "Keep every change small",
}


def parse(text):
    head, _, body = text.removeprefix("---\n").partition("\n---\n")
    meta = dict(line.split(": ", 1) for line in head.splitlines() if ": " in line)
    if not {"name", "description"} <= set(meta):
        raise ValueError("a SKILL.md needs name and description")
    by_sentence = {sentence: rule for rule, sentence in RULES.items()}
    rules = []
    for line in body.splitlines():
        if line.startswith("- "):
            if line[2:] not in by_sentence:
                raise ValueError(f"no behavior for the rule: {line[2:]}")
            rules.append(by_sentence[line[2:]])
    return meta, rules


def load(version):
    return parse((SKILLS / version / "repo-change" / "SKILL.md").read_text())[1]


def render(rules):
    head = (SKILLS / "current" / "repo-change" / "SKILL.md").read_text().split("\n- ")[0]
    return head + "".join(f"\n- {RULES[r]}" for r in RULES if r in rules) + "\n"
