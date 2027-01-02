"""Everything the page shows for one wording of rule 4, calculated from the labels."""

import csv
import io
import json
import random
from functools import lru_cache
from math import floor

from .agreement import alpha, alpha_range, exact_p
from .data import habits, make_labels
from .model import NaiveBayes, majority
from .rules import analyse

LIMIT = 0.80
TODAY_IS = "Monday, January 4, 2027"
SOURCES = ("chat", "email", "web form", "phone")
WORDINGS = ("today", "a", "b", "c")
RULE4 = {
    "today": "If a message names more than one wish, choose the one that matters most.",
    "a": "If a message names more than one wish, choose the wish that is named first.",
    "b": ("If a message names more than one wish, choose the wish that still stands at the end. "
          "What was already tried does not count. If two still stand: money back before repair, "
          "repair before cancel."),
    "c": "If a message names more than one wish, choose the extra label More than one wish; a person reads it.",
}
EXAMPLES_B = (
    "\"I sent it in for repair twice. Now I want my money back.\" is Money back.",
    "\"Fix the speaker and cancel my refill plan.\" is Repair or replace.",
)
NAMES = {"M": "Money back", "R": "Repair or replace", "C": "Cancel", "Q": "Just a question",
         "X": "More than one wish"}
RULES = {
    1: "Money back: the customer wants money returned, all or part of it.",
    2: "Repair or replace: the customer wants the item fixed or a new one.",
    3: "Cancel: the customer wants to stop an order or a plan, also only the next delivery.",
    5: "A question that only names a wish is Just a question: \"Can one get money back here?\"",
    6: "If the message asks for nothing, even an angry one, it is Just a question.",
}
CONTROL = 40
EXAMPLE_ID_TEXT = "Caller sent the watch in for repair twice"

TRAIN = make_labels.read_messages("messages_train.txt")
TEST = make_labels.read_messages("messages_test.txt")
TODAY_LABELS = make_labels.label_all(TRAIN, habits.FIRST_THREE, "today")
USES_RULE_4 = tuple(m["id"] for m in TRAIN if any(r == 4 for _, r in TODAY_LABELS[m["id"]]))
_others = [m["id"] for m in TRAIN if m["id"] not in set(USES_RULE_4)]
CONTROL_IDS = tuple(sorted(random.Random(make_labels.SEED).sample(_others, CONTROL)))


def decide(value):
    return "Deliver" if value >= LIMIT - 1e-9 else "Hold"


def shown(value):
    """Two decimals, cut rather than rounded, so that a held 0.798 never reads as 0.80."""
    return f"{floor(value * 100 + 1e-7) / 100:.2f}"


def labels_for(wording):
    """id -> three (labeler, label, rule). Only messages under rule 4 are labeled again."""
    rows = {m["id"]: [(who, *TODAY_LABELS[m["id"]][i]) for i, who in enumerate(habits.FIRST_THREE)]
            for m in TRAIN}
    if wording != "today":
        again = set(USES_RULE_4)
        for m in TRAIN:
            if m["id"] in again:
                rows[m["id"]] = [(who, *make_labels.read_one(m, who, wording))
                                 for who in habits.OTHER_THREE]
    return rows


def training_rows(wording):
    rows = labels_for(wording)
    out = []
    for m in TRAIN:
        label = majority([lab for _, lab, _ in rows[m["id"]]])
        if label:
            out.append({**m, "label": label, "three": rows[m["id"]]})
    return out


def _model_run(wording):
    rows = training_rows(wording)
    model = NaiveBayes([r["text"] for r in rows], [r["label"] for r in rows])
    result = []
    for m in TEST:
        guess = model.predict(m["text"])
        outcome = "person" if guess == "X" else "right" if guess == m["owner"] else "wrong"
        result.append((m["source"], outcome))
    return result, len(TRAIN) - len(rows)


def _count(run, outcome, source=None):
    return sum(o == outcome and (source is None or s == source) for s, o in run)


def _labels_only(unit):
    return [lab for _, lab, _ in unit]


def _batch(source, rows, weak):
    ids = [m["id"] for m in TRAIN if m["source"] == source]
    units = [_labels_only(rows[i]) for i in ids]
    value = alpha(units)
    low, high = alpha_range(units)
    split = [i for i in ids if len(set(_labels_only(rows[i]))) > 1]
    on_weak = [i for i in split if any(r == weak for _, _, r in rows[i])]
    return {"source": source, "agreement": value, "shown": shown(value), "low": shown(low),
            "high": shown(high), "state": decide(value), "close": low < LIMIT <= high,
            "splits": len(split), "splits_on_weak": len(on_weak), "right": 0}


def _step(batch, wording, weak):
    if batch["state"] == "Hold":
        why = f"Agreement {batch['shown']} is below 0.80."
        if weak:
            why += f" {batch['splits_on_weak']} of its {batch['splits']} split messages are under rule {weak}."
        if wording == "today":
            return why, (f"Rewrite rule {weak or 4} and try the new wording on this batch."
                         if weak else "Read the split messages with the three labelers."), \
                "Labeling program lead", "Tuesday, January 5"
        return why, "Keep this batch back and reword rule 4 again.", "Labeling program lead", \
            "Wednesday, January 6"
    why = f"Agreement {batch['shown']} is at or above 0.80."
    if batch["close"]:
        why += " The range reaches below 0.80."
    step = "Send its labels file to the model team."
    if wording == "c":
        step = "Send its labels file, and name who reads the messages marked More than one wish."
    return why, step, "Labeling program lead", "Monday, January 4"


def _example(rows, wording):
    m = next(x for x in TRAIN if x["text"].startswith(EXAMPLE_ID_TEXT))
    return {"source": m["source"], "text": m["text"], "owner": NAMES[m["owner"]],
            "labels": [{"labeler": who, "label": NAMES[lab], "rule": rule} for who, lab, rule in rows[m["id"]]],
            "split": len({lab for _, lab, _ in rows[m["id"]]}) > 1}


def _gain(before, now):
    pairs = [(b, n) for (_, b), (_, n) in zip(before, now) if "person" not in (b, n)]
    right_now = sum(b == "wrong" and n == "right" for b, n in pairs)
    wrong_now = sum(b == "right" and n == "wrong" for b, n in pairs)
    p = exact_p(right_now, wrong_now)
    verdict = "no clear difference" if p >= 0.05 else "better" if right_now > wrong_now else "worse"
    return {"right_now": right_now, "wrong_now": wrong_now, "p": p, "verdict": verdict}


def _names(batches):
    names = [b["source"] for b in batches]
    joined = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
    return f"the {joined} batch" + ("es" if len(names) > 1 else "")


def _sentence(wording, batches, weak, share_of_ten, gain, agreement_rose, to_person):
    held = [b for b in batches if b["state"] == "Hold"]
    if wording == "today":
        if not held:
            return "All four batches can go."
        if weak:
            return f"Hold {_names(held)}: rule {weak} causes {share_of_ten} of every 10 disagreements."
        return f"Hold {_names(held)}: no single rule explains the disagreement."
    if gain["verdict"] == "worse":
        more = gain["wrong_now"] - gain["right_now"]
        first = "people agree more, and " if agreement_rose else ""
        return f"Do not use this wording: {first}the model gets {more} more messages wrong."
    if held:
        return f"Not yet: {_names(held)} still agree{'s' if len(held) == 1 else ''} below 0.80."
    if wording == "c":
        if to_person:
            return f"Works, and a person has to read 1 of every {round(len(TEST) / to_person)} messages."
        return "Works: all four batches can go."
    if gain["verdict"] == "better":
        more = gain["right_now"] - gain["wrong_now"]
        return f"Use this wording: all four batches can go, and the model gets {more} more messages right."
    return "Use this wording: all four batches can go, with no clear difference for the model."


def _figures(wording, rows, run):
    units = [_labels_only(rows[m["id"]]) for m in TRAIN]
    value = alpha(units)
    low, high = alpha_range(units)
    return {"agreement": value, "agreement_shown": shown(value), "low": shown(low), "high": shown(high),
            "right": _count(run, "right"), "wrong": _count(run, "wrong"), "person": _count(run, "person"),
            "phone_right": _count(run, "right", "phone"), "phone_person": _count(run, "person", "phone")}


@lru_cache(maxsize=None)
def build(wording):
    """One press. Cached: the same press gives the same answer and costs nothing the second time."""
    rows = labels_for(wording)
    found = analyse([rows[m["id"]] for m in TRAIN])
    weak = found["weak"]
    run, left_out = _model_run(wording)
    figures = _figures(wording, rows, run)
    if wording == "today":
        before, before_run, gain = figures, run, None
    else:
        before_run = _model_run("today")[0]
        before = _figures("today", labels_for("today"), before_run)
        gain = _gain(before_run, run)

    batches = [_batch(s, rows, weak) for s in SOURCES]
    for b in batches:
        b["right"], b["person"] = _count(run, "right", b["source"]), _count(run, "person", b["source"])
        b["reason"], b["step"], b["role"], b["due"] = _step(b, wording, weak)

    weak_row = next((r for r in found["rules"] if r["rule"] == weak), None)
    share = round(10 * weak_row["split"] / found["split_total"]) if weak_row else None
    rules = []
    for r in found["rules"]:
        without = [_labels_only(rows[m["id"]]) for m in TRAIN
                   if not any(rule == r["rule"] for _, _, rule in rows[m["id"]])]
        rules.append({**r, "without": shown(alpha(without))})

    relabel = None
    if wording != "today":
        today = labels_for("today")
        kept = 0
        for i in CONTROL_IDS:
            message = next(m for m in TRAIN if m["id"] == i)
            new = majority([make_labels.read_one(message, w, wording)[0] for w in habits.OTHER_THREE])
            kept += new == majority(_labels_only(today[i]))
        relabel = {"messages": len(USES_RULE_4), "control": CONTROL, "kept": kept,
                   "labels": 3 * (len(USES_RULE_4) + CONTROL), "all_labels": 3 * len(TRAIN)}

    return {
        "wording": wording,
        "sentence": _sentence(wording, batches, weak, share, gain,
                              figures["agreement"] > before["agreement"], figures["person"]),
        "now": figures, "before": None if wording == "today" else before, "gain": gain,
        "batches": batches, "example": _example(rows, wording), "rules": rules,
        "split_total": found["split_total"], "weak": weak, "persons": found["persons"],
        "left_out": left_out, "relabel": relabel,
    }


def labels_rows(wording):
    """The labels file: delivered batches only."""
    delivered = {b["source"] for b in build(wording)["batches"] if b["state"] == "Deliver"}
    out = []
    for r in training_rows(wording):
        if r["source"] not in delivered:
            continue
        rule = next(rule for _, lab, rule in r["three"] if lab == r["label"])
        out.append({"text": r["text"], "label": NAMES[r["label"]],
                    "labels": [NAMES[lab] for _, lab, _ in r["three"]], "rule": rule,
                    "wording": "today" if wording == "today" else wording.upper(), "source": r["source"]})
    return out


def labels_file(wording):
    return "".join(json.dumps(row) + "\n" for row in labels_rows(wording))


def decisions_file(wording):
    out = io.StringIO()
    sheet = csv.writer(out, lineterminator="\r\n")
    sheet.writerow(["Source", "Agreement (1 is perfect)", "State", "Reason", "Next step", "Role", "Due day"])
    for b in build(wording)["batches"]:
        sheet.writerow([b["source"].capitalize(), b["shown"], b["state"], b["reason"], b["step"],
                        b["role"], b["due"]])
    return out.getvalue()
