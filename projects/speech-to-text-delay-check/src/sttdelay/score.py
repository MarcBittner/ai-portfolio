"""Wrong words, by the usual word error rate, on text already tidied."""

import jiwer


def mark(said, heard):
    """The heard words, each marked same, wrong (with the word said) or extra, and the missing ones."""
    ref, hyp = said.split(), heard.split()
    if not hyp:
        return [["missing", w] for w in ref]
    out = []
    for c in jiwer.process_words(said, heard).alignments[0]:
        r, h = ref[c.ref_start_idx:c.ref_end_idx], hyp[c.hyp_start_idx:c.hyp_end_idx]
        if c.type == "equal":
            out += [["same", w] for w in h]
        elif c.type == "substitute":
            out += [["wrong", w, s] for w, s in zip(h, r, strict=True)]
        elif c.type == "insert":
            out += [["extra", w] for w in h]
        else:
            out += [["missing", w] for w in r]
    return out


def count_errors(said, heard):
    """Errors (wrong, missing and extra words) and spoken words, summed over all sentences."""
    words = sum(len(s.split()) for s in said)
    errors = sum(kind != "same" for s, h in zip(said, heard, strict=True) for kind, *_ in mark(s, h))
    return errors, words
