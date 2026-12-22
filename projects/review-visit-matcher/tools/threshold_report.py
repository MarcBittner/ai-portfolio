#!/usr/bin/env python3
"""Precision and coverage of automatic linking at several score thresholds, against hand labels.

  python3 tools/threshold_report.py http://localhost:8080   (after Pull new reviews)
"""
import csv, json, os, sys, urllib.request

MARGIN = 0.15
TRUTH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "truth.csv")


def pick(candidates, threshold, margin=MARGIN):
    """The visit the rules would link on their own at this threshold, or None."""
    ranked = sorted(candidates, key=lambda c: -float(c["score"]))
    if not ranked or float(ranked[0]["score"]) < threshold:
        return None
    if len(ranked) > 1 and float(ranked[0]["score"]) - float(ranked[1]["score"]) < margin - 1e-9:
        return None
    return ranked[0]["visitId"]


def report(reviews, truth, thresholds=(0.5, 0.6, 0.7, 0.8, 0.9)):
    labelled = [r for r in reviews if r["externalId"] in truth]
    rows = []
    for t in thresholds:
        linked = [(r, pick(r["candidates"], t)) for r in labelled]
        linked = [(r, v) for r, v in linked if v]
        right = sum(v == truth[r["externalId"]] for r, v in linked)
        rows.append({"threshold": t, "linked": len(linked), "right": right, "labelled": len(labelled)})
    return rows


def main(base):
    with urllib.request.urlopen(base.rstrip("/") + "/api/board", timeout=20) as res:
        reviews = json.load(res)["reviews"]
    with open(TRUTH, newline="") as f:
        truth = {row["external_id"]: row["visit_id"] for row in csv.DictReader(f)}
    print("threshold  linked  right  labelled")
    for r in report(reviews, truth):
        print(f"{r['threshold']:>9}  {r['linked']:>6}  {r['right']:>5}  {r['labelled']:>8}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8080")
