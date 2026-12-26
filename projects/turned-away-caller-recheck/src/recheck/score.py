"""Compares verdicts with what a lawyer decided on the same past calls."""


def tally(labels: dict[str, str], verdicts: dict[str, str]) -> dict:
    wrong = [i for i, v in labels.items() if v != "declined"]
    reviewed = [i for i in labels if verdicts[i] != "declined"]
    return {
        "calls": len(labels), "wrong": len(wrong), "reviewed": len(reviewed),
        "found": sum(i in reviewed for i in wrong),
        "missed": [i for i in wrong if i not in reviewed],
        "needless": [i for i in reviewed if labels[i] == "declined"],
        # Reading the same number of calls picked at random finds the same share of the wrong ones.
        "random": round(len(reviewed) * len(wrong) / len(labels), 1) if labels else 0,
    }
