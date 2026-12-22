"""One harness for every approach: a field is read right, read wrong, or left for a person."""
import torch

from . import rules
from .features import encode
from .synth import FIELDS, LABELS


def propose(model, docs, shading=True, noise=0.0, drop=()):
    """For each document, field -> (word index, probability)."""
    batch = encode(docs, shading, noise)
    with torch.inference_mode():
        p = model(batch, drop).softmax(2) * batch["mask"].unsqueeze(2)
    out = []
    for i in range(len(docs)):
        fields = {}
        for name in FIELDS:
            v, j = p[i, :, LABELS.index(name)].max(0)
            fields[name] = (int(j), float(v))
        out.append(fields)
    return out


def predict(model, docs, shading=True, noise=0.0):
    if model is None:
        return [{k: (j, 1.0) if j is not None else (None, 0.0) for k, j in rules.extract(d).items()} for d in docs]
    out = []
    for s in range(0, len(docs), 16):
        out += propose(model, docs[s:s + 16], shading, noise)
    return out


def score(docs, preds, threshold):
    total = right = wrong = clean = 0
    per = {f: [0, 0] for f in FIELDS}
    for doc, fields in zip(docs, preds, strict=True):
        doc_ok = True
        for name, (j, p) in fields.items():
            total += 1
            per[name][1] += 1
            accepted = j is not None and p >= threshold
            ok = accepted and doc.words[j].label == LABELS.index(name)
            right += ok
            wrong += accepted and not ok
            per[name][0] += ok
            doc_ok &= ok
        clean += doc_ok
    return {
        "fields": total,
        "read_right": round(right / total, 4),
        "read_wrong": round(wrong / total, 4),
        "left_for_person": round((total - right - wrong) / total, 4),
        "documents_untouched": round(clean / len(docs), 4),
        "per_field": {k: round(v[0] / v[1], 4) for k, v in per.items()},
    }


def pick_threshold(docs, preds, max_wrong=0.01):
    """Chosen on validation pages, never on the test pages."""
    for t in (0.0, 0.3, 0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.93, 0.95, 0.97, 0.98, 0.99):
        if score(docs, preds, t)["read_wrong"] <= max_wrong:
            return t
    return 0.99


def gate(candidate, production):
    """A candidate ships only if it is no more wrong and reads at least as much, on every slice."""
    reasons = []
    for name in candidate["slices"]:
        c, p = candidate["slices"][name], production["slices"][name]
        label = name.replace("_", " ")
        if c["read_wrong"] > p["read_wrong"] + 0.002:
            reasons.append(f"{label}: wrong values rise from {p['read_wrong']:.1%} to {c['read_wrong']:.1%}")
        if c["read_right"] < p["read_right"] - 0.005:
            reasons.append(f"{label}: fields read fall from {p['read_right']:.1%} to {c['read_right']:.1%}")
    return {"ship": not reasons, "reasons": reasons}
