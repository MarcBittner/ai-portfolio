import hashlib
import json
from collections import Counter
from pathlib import Path

from .data import LOG, REQUESTS, TEAMS, rules_for
from .engine import OWN_LEVELS, decide, loosen, matches, settings_file

WORDS = {"allow": "Allowed", "ask": "Ask a person first", "deny": "Stopped"}
CHECK_FILE = Path(__file__).parent / "claude_check.json"


def _view(rule):
    return {"level": rule.level, "effect": rule.effect, "pattern": rule.pattern, "why": rule.why}


def settings_text(rules):
    return json.dumps(settings_file(rules), indent=2) + "\n"


def recorded_check(request_id, loosened, text):
    """What Claude Code itself did with this very file, or None when the file has changed since."""
    if not CHECK_FILE.exists():
        return None
    record = json.loads(CHECK_FILE.read_text())
    run = record["runs"].get(f"{request_id}:{'after' if loosened else 'before'}")
    if not run or run["settings_sha256"] != hashlib.sha256(text.encode()).hexdigest():
        return None
    return {"version": record["version"], "date": record["date"], "effect": run["effect"], "message": run["message"]}


def _verdict(rules, request):
    answer = decide(rules, request)
    return {
        "effect": answer.effect,
        "word": WORDS[answer.effect],
        "rule": _view(answer.rule) if answer.rule else None,
        "lost": [_view(r) for r in answer.lost],
    }


def _explain(before, after):
    effect = after["effect"]
    rule = after["rule"]
    if effect == before["effect"] == "allow":
        return f"It was already “{after['word']}”. Nothing needed loosening."
    if effect != before["effect"]:
        changed = f"The answer changed from “{before['word']}” to “{after['word']}”."
        if effect == "allow":
            return changed
        return f"{changed} The {rule['level']} rule {rule['pattern']} still applies, and a team lead cannot undo it."
    return (f"It stays “{after['word']}”. The {rule['level']} rule {rule['pattern']} still matches, and Claude Code "
            f"reads every {rule['effect']} rule before any allow rule, whatever level it comes from. "
            f"A team lead cannot undo it.")


def _recount(team, old, new):
    changed = Counter()
    for log_team, request in LOG:
        if log_team == team:
            was, now = decide(old, request).effect, decide(new, request).effect
            if was != now:
                changed[(request.value, WORDS[was], WORDS[now])] += 1
    return {
        "total": len(LOG),
        "changed": sum(changed.values()),
        "rows": [{"request": v, "was": was, "now": now, "times": n} for (v, was, now), n in changed.items()],
    }


def check(request_id, loosened):
    team, request, _, asked = REQUESTS[request_id]
    original = rules_for(team)
    before = _verdict(original, request)
    rules = loosen(original, request) if loosened else original
    text = settings_text(rules)
    result = {
        "asked": asked,
        "team": TEAMS[team]["name"],
        "unit": TEAMS[team]["unit"],
        "job": TEAMS[team]["job"],
        "answer": _verdict(rules, request) if loosened else before,
        "file": text,
        "claude": recorded_check(request_id, loosened, text),
        "change": None,
    }
    if loosened:
        removed = [_view(r) for r in original
                   if r.level in OWN_LEVELS and r.effect != "allow" and matches(r.pattern, request)]
        added = [_view(r) for r in rules if r not in original]
        result["change"] = {
            "before": before["word"],
            "removed": removed,
            "added": added,
            "explanation": _explain(before, result["answer"]),
            "log": _recount(team, original, rules),
        }
    return result
