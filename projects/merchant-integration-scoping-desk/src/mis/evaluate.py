"""Rules-only evaluation on labelled emails and replay logs. Never calls a model."""

from __future__ import annotations

from . import events, profile
from .samples import EVAL_LOGS, EVAL_NOTES


def run() -> dict:
    fields = {}
    for field, idx in (("platform", 1), ("capture", 2)):
        right = wrong = abstain = 0
        misses = []
        for text, *labels in EVAL_NOTES:
            got = profile.from_rules(text)[field]["value"]
            want = labels[idx - 1]
            if got == want:
                right += 1
            elif got == "unknown":
                abstain += 1
                misses.append({"text": text, "want": want, "got": got})
            else:
                wrong += 1
                misses.append({"text": text, "want": want, "got": got})
        n = len(EVAL_NOTES)
        fields[field] = {"n": n, "right": right, "abstained": abstain, "wrong": wrong, "misses": misses}
    tp = fp = fn = 0
    logs = []
    for evts, totals, gw, want in EVAL_LOGS:
        got = {f["code"] for f in events.replay(evts, gw, totals)}
        tp += len(got & want)
        fp += len(got - want)
        fn += len(want - got)
        logs.append({"gateway": gw, "expected": sorted(want), "found": sorted(got), "match": got == want})
    return {"extraction": fields, "replay": {"logs": logs, "true_positive": tp, "false_positive": fp, "missed": fn,
                                             "exact_logs": sum(x["match"] for x in logs), "n": len(logs)}}
