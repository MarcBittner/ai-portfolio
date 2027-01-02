"""Walks the trees that scikit-learn trained, in plain Python."""

import json
import math


class Forest:
    def __init__(self, data):
        self.baseline, self.trees = data["baseline"], data["trees"]

    @classmethod
    def load(cls, path):
        return cls(json.loads(path.read_text()))

    def predict(self, row):
        total = self.baseline
        for tree in self.trees:
            node = tree[0]
            # A node: [feature, threshold, left, right, missing goes left] or [value].
            while len(node) > 1:
                x = row[node[0]]
                left = node[4] if math.isnan(x) else x <= node[1]
                node = tree[node[2] if left else node[3]]
            total += node[0]
        return total
