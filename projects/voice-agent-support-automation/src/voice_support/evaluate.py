"""Offline eval against the hand-labelled tickets. No model involved, so it reproduces to the digit."""

from . import classify as clf
from .data import TICKETS
from .pipeline import ANALYSES


def _per_class(pairs: list[tuple[str, str]]) -> dict[str, dict]:
    out = {}
    for cat in sorted({t for t, _ in pairs}):
        tp = sum(1 for t, p in pairs if t == cat and p == cat)
        fp = sum(1 for t, p in pairs if t != cat and p == cat)
        fn = sum(1 for t, p in pairs if t == cat and p != cat)
        out[cat] = {"n": tp + fn, "precision": round(tp / (tp + fp), 2) if tp + fp else None,
                    "recall": round(tp / (tp + fn), 2) if tp + fn else None}
    return out


def run() -> dict:
    truth = [t["truth"] for t in TICKETS]
    ours = [ANALYSES[t["id"]]["classification"]["category"] for t in TICKETS]
    base = [clf.text_only(t) for t in TICKETS]
    n = len(TICKETS)
    unsafe = [t["id"] for t in TICKETS
              if ANALYSES[t["id"]]["route"] == "auto" and (ANALYSES[t["id"]]["classification"]["category"] != t["truth"]
                                                           or not ANALYSES[t["id"]]["replay"]["verified"])]
    need_human = [t for t in TICKETS if t["truth_route"] == "human"]
    caught = [t for t in need_human if ANALYSES[t["id"]]["route"] == "human"]
    could_auto = [t for t in TICKETS if t["truth_route"] == "auto"]
    got_auto = [t for t in could_auto if ANALYSES[t["id"]]["route"] == "auto"]
    wrong = [{"id": t["id"], "truth": t["truth"], "classifier": c, "text_only": b, "route": ANALYSES[t["id"]]["route"]}
             for t, c, b in zip(TICKETS, ours, base, strict=True) if c != t["truth"] or b != t["truth"]]
    return {
        "tickets": n,
        "classifier_accuracy": round(sum(a == b for a, b in zip(truth, ours, strict=True)) / n, 3),
        "text_only_accuracy": round(sum(a == b for a, b in zip(truth, base, strict=True)) / n, 3),
        "per_class": _per_class(list(zip(truth, ours, strict=True))),
        "per_class_text_only": _per_class(list(zip(truth, base, strict=True))),
        "unsafe_auto_sends": unsafe,
        "human_required_recall": round(len(caught) / len(need_human), 3),
        "human_required": len(need_human),
        "human_required_caught": len(caught),
        "automation_recall": round(len(got_auto) / len(could_auto), 3),
        "automatable": len(could_auto),
        "automated": len(got_auto),
        "misses": wrong,
        "gate": {"unsafe_auto_sends == 0": not unsafe, "human_required_recall == 1.0": len(caught) == len(need_human)},
    }
