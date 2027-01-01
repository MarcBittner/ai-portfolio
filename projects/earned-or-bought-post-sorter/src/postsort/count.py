"""Holds the sorter against the older posts' answers, which were set by hand before the sorter was written."""
import csv

from .sort import bought_share, database, verdict


def count(brand, choice, answers, db=None):
    db = db or database(brand)
    result = {"cases": 0, "right": 0, "bought_called_hit": 0, "other_called_hit": 0, "missed_hits": 0,
              "cannot": 0, "answered_unknown": 0, "verdicts": {}}
    with open(answers) as f:
        for row in csv.DictReader(f):
            post = brand["posts"][row["id"]]
            group = verdict(db, brand, post, choice)["group"]
            truth = row["answer"]
            result["cases"] += 1
            result["verdicts"][post.id] = group
            share = None if post.deleted else bought_share(post)
            mostly_bought = share is not None and share >= 0.5
            if group == "cannot":
                result["cannot"] += 1
                result["right"] += truth == "unknown"
            elif truth == "unknown":
                result["answered_unknown"] += 1
            elif truth == "hit" and group != "hit":
                result["missed_hits"] += 1
            elif truth == "not" and group == "hit":
                result["bought_called_hit" if mostly_bought else "other_called_hit"] += 1
            else:
                result["right"] += 1
    return result
