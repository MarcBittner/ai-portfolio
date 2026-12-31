import random

import pytest

from rulefinder.engine import LEVELS, Request, Rule, decide, loosen, matches, settings_file

STRICT = {"allow": 0, "ask": 1, "deny": 2}
COMMANDS = ["git push origin main", "git push origin fix", "npm install date-fns", "npm test", "curl https://x.test"]
PATTERNS = ["Bash(git push *)", "Bash(git push * main)", "Bash(npm install *)", "Bash(npm *)", "Bash(npm test)",
            "Bash(curl *)", "Bash(*)", "Bash(git *)"]


# Rows from the table on the permissions page of the Claude Code documentation.
@pytest.mark.parametrize("rule,command,expected", [
    ("Bash(npm run build)", "npm run build", True),
    ("Bash(npm run build)", "npm run build --watch", False),
    ("Bash(npm run *)", "npm run", True),
    ("Bash(npm run *)", "npm install", False),
    ("Bash(git log * main)", "git log --oneline main", True),
    ("Bash(git log * main)", "git log main", False),
    ("Bash(git * main)", "git push origin main", True),
    ("Bash(* --version)", "node --version", True),
    ("Bash(ls *)", "ls", True),
    ("Bash(ls *)", "lsof", False),
    ("Bash(ls*)", "lsof", True),
    ("Bash(* --help *)", "npm --help", False),
    ("Bash(ls:*)", "ls -la", True),
    ("Bash", "anything at all", True),
])
def test_command_patterns_match_as_documented(rule, command, expected):
    assert matches(rule, Request("command", command)) is expected


@pytest.mark.parametrize("rule,kind,value,expected", [
    ("WebFetch(domain:example.com)", "web", "example.com", True),
    ("WebFetch(domain:example.com)", "web", "docs.example.com", False),
    ("WebFetch(domain:*.example.com)", "web", "a.b.example.com", True),
    ("WebFetch(domain:*.example.com)", "web", "example.com", False),
    ("mcp__tracker", "connector", "mcp__tracker__create_issue", True),
    ("mcp__tracker__*", "connector", "mcp__tracker__create_issue", True),
    ("mcp__tracker__get_*", "connector", "mcp__tracker__create_issue", False),
    ("mcp__track", "connector", "mcp__tracker__create_issue", False),
    ("Read(./data/customers/**)", "data", "data/customers/a.json", True),
    ("Read(./data/customers/**)", "data", "data/test/a.json", False),
    ("Read(./data/customers/**)", "command", "cat data/customers/a.json", False),
])
def test_other_patterns(rule, kind, value, expected):
    assert matches(rule, Request(kind, value)) is expected


def test_deny_is_read_before_ask_before_allow_whatever_the_level():
    push = Request("command", "git push origin main")
    rules = [Rule("team", "allow", "Bash(git push * main)"), Rule("firm", "ask", "Bash(git *)"),
             Rule("use case", "deny", "Bash(git push *)")]
    answer = decide(rules, push)
    assert (answer.effect, answer.rule.level) == ("deny", "use case")
    assert [r.effect for r in answer.lost] == ["ask", "allow"]


def test_among_equal_rules_the_higher_level_is_named():
    rules = [Rule("team", "deny", "Bash(git push *)"), Rule("firm", "deny", "Bash(git push * main)")]
    assert decide(rules, Request("command", "git push origin main")).rule.level == "firm"


def test_no_rule_means_claude_code_asks():
    answer = decide([], Request("command", "npm publish"))
    assert (answer.effect, answer.rule, answer.lost) == ("ask", None, [])


def test_a_file_no_rule_covers_is_read_without_a_prompt():
    assert decide([], Request("data", "data/notes.txt")).effect == "allow"


def test_loosening_what_the_firm_forbids_changes_nothing():
    push = Request("command", "git push origin main")
    rules = [Rule("firm", "deny", "Bash(git push * main)"), Rule("team", "allow", "Bash(git push *)")]
    after = loosen(rules, push)
    assert decide(after, push).effect == "deny"
    assert ("team", "allow", "Bash(git push origin main)") in [(r.level, r.effect, r.pattern) for r in after]


def test_loosening_the_teams_own_rule_changes_the_answer_and_its_neighbours():
    install = Request("command", "npm install date-fns")
    after = loosen([Rule("team", "ask", "Bash(npm install *)")], install)
    assert decide(after, install).effect == "allow"
    assert decide(after, Request("command", "npm install zod")).effect == "allow"


def test_loosening_keeps_what_the_level_above_still_asks():
    query = Request("connector", "mcp__warehouse__run_query")
    after = loosen([Rule("firm", "ask", "mcp__warehouse__*"), Rule("team", "deny", "mcp__warehouse__run_query")], query)
    assert (decide(after, query).effect, decide(after, query).rule.level) == ("ask", "firm")


def random_rules(rng, size):
    return [Rule(rng.choice(LEVELS), rng.choice(list(STRICT)), rng.choice(PATTERNS)) for _ in range(size)]


@pytest.mark.parametrize("seed", range(400))
def test_random_rule_sets_never_undo_a_no_from_above(seed):
    rng = random.Random(seed)
    rules = random_rules(rng, rng.randint(1, 10))
    request = Request("command", rng.choice(COMMANDS))
    above = [r for r in rules if r.level in ("firm", "business unit") and matches(r.pattern, request)]
    floor = max((STRICT[r.effect] for r in above if r.effect != "allow"), default=0)

    # Whatever the team and use case do below: rewrite, drop, add or loosen.
    below = [r for r in random_rules(rng, rng.randint(0, 8)) if r.level in ("team", "use case")]
    keep = [r for r in rules if r.level in ("firm", "business unit")]
    for changed in (rules, keep + below, loosen(rules, request), loosen(loosen(keep + below, request), request)):
        assert STRICT[decide(changed, request).effect] >= floor

    shuffled = rng.sample(rules, len(rules))
    assert decide(shuffled, request).effect == decide(rules, request).effect

    made = settings_file(rules)["permissions"]
    flat = [Rule("firm", effect, p) for effect in STRICT for p in made[effect]]
    assert decide(flat, request).effect == decide(rules, request).effect
