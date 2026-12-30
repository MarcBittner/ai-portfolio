"""Timing and plain-speech checks for a narrated lesson of about six minutes."""
from __future__ import annotations

import re

WORDS_PER_MINUTE = 140
LONG_SENTENCE = 25

SAMPLE = """## Cold open
It is three in the morning. Checkout is failing. Your AI agent is already typing. The next command it wants to run is kubectl delete. Do you let it?
Most of us answer too fast, in one of two ways. Some say no, never, the agent only reads documentation. Others say sure, it has been right all week. Both answers cost you. In this lesson we find the answer in between, and you will write it down as rules a machine can follow.

## The new colleague
Think of an agent as a new colleague. It reads fast. It knows a lot of commands. It has never seen your last outage, and it does not know which database is the one nobody can restore.
You would not hand that colleague your admin key on the first morning. You would let them look around. You would ask them to check with you before they change anything. And there would be a few things you would stop them from doing, no matter how sure they sounded.
That is the whole idea. We are not judging whether the agent is clever. We are deciding what happens when it is wrong.

## Three answers
Every command the agent proposes gets one of three answers. Allow means run it now. Ask means stop and wait for a person. Block means it never runs.
Listing pods changes nothing, so we allow it. Reading logs changes nothing, so we allow that too. A rollout restart changes production, so it waits for a person. Deleting a namespace destroys things we cannot bring back, so it is blocked.
Notice what happens if you block too much. The agent can no longer help, people switch it off, and then they paste commands from a chat window by hand. A rule that nobody can live with protects nobody.

## Writing the rules
A rule is an answer and a pattern. The pattern is the command, with a star where anything can go. Rules are read from the top, and the first one that matches wins. When nothing matches, we ask. That default matters. A command you forgot about should reach a person, not run on its own.

## The trap
Here is the mistake almost everyone makes first. Reading is safe, you think, so you allow every kubectl get. It works. The agent lists pods, lists services, lists deployments. Then it asks for a secret, in full, as text. That was a get too.
Your wide rule said yes before your careful rule was ever read. So the narrow rule has to sit above the wide one. Secrets first, then reading.

## The second trap
Now look at this command. It starts with get pods, then two ampersands, then delete namespace. Your pattern sees a friendly first word and a star that swallows the rest. The shell sees two commands.
So we add one more family of rules. Anything that chains or pipes commands together waits for a person. Is that a full shell parser? No. It is a seat belt, and the cluster still needs its own permissions underneath. Give the agent a role that cannot delete a namespace, and a bad rule becomes an annoying afternoon instead of an outage.

## Test the check
One more thing, and it is the one I care about most. How do you know your rules are right? Because they passed? A check that only tries the commands you already thought of will pass almost anything.
So keep a few wrong answers next to the right one. Allow everything. Block everything. Right rules in the wrong order. Run your checks against each of them. If a wrong answer passes, the problem is in the check, and you fix the check before you trust the green tick.

## Your turn
Open the lab. The agent is on call and checkout is failing. You will see the commands it wants to run, and a starting policy that looks reasonable. Run the checks and read the first failure out loud. Then change one rule, and run them again.
The checks also try commands you have not seen, because production will do the same. When all of them pass, pick the rule that saved you, and explain to yourself why it sits exactly where it does. If you can explain that, you can defend it in a review.
"""


def review(text: str) -> dict:
    sections, name, words = [], "Start", 0
    for line in text.splitlines():
        if line.startswith("## "):
            if words:
                sections.append((name, words))
            name, words = line[3:].strip() or "Section", 0
        else:
            words += len(line.split())
    if words:
        sections.append((name, words))
    total = sum(w for _, w in sections)
    body = " ".join(line for line in text.splitlines() if not line.startswith("#"))
    long = [s.strip() for s in re.split(r"(?<=[.!?])\s+", body) if len(s.split()) > LONG_SENTENCE]
    minutes = total / WORDS_PER_MINUTE
    notes = []
    if minutes > 6.5:
        notes.append("Over six minutes: split the lesson.")
    elif minutes < 4:
        notes.append("Room left: about six minutes is the aim, so there is time for a demo walk-through.")
    if "lab" not in body.lower():
        notes.append("The lesson never sends the learner to the lab.")
    first = re.split(r"(?<=[.!?])\s+", body.strip())[0] if body.strip() else ""
    if len(first.split()) > 15:
        notes.append("The first sentence is long for an opening.")
    return {"words": total, "minutes": round(minutes, 1), "sections": [{"name": n, "seconds": round(w * 60 / WORDS_PER_MINUTE)} for n, w in sections], "long": long, "notes": notes}
