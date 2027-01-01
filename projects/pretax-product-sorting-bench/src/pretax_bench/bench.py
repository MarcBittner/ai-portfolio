"""Scores the recorded answers. Every figure on the page is counted here from data/."""

import json
import os
from functools import lru_cache
from pathlib import Path

from . import rules

DATA = Path(os.environ.get("BENCH_DATA") or Path(__file__).resolve().parents[2] / "data")
NEW_ANSWER = "faq-15"
DEDUCTION_ONLY = ("p502-nonprescription-not", "p502-stop-smoking")
WAYS = {
    "short": "Small model, short prompt",
    "found": "Small model with rule text",
    "large": "Larger model with rule text, all 80",
    "cascade": "Small first, larger where code sends on",
}
PLACE_NAMES = {
    "yes": "Yes, no diagnosis needed",
    "condition": "Only to treat a diagnosed illness",
    "no": "No",
    "person": "Staff decide",
}
SENT_ON = {
    "quote": "its quoted sentence is not word for word in the passage",
    "kind": "the passage it quoted is about another kind of product",
    "disagree": "two differently worded prompts gave different places",
}
CAUSES = {
    "silent": "The rules are silent, and it answered anyway",
    "search": "Search did not hand it a passage that decides this",
    "deduction": "It applied the tax deduction rule, not the account rule",
    "quote": "Its sentence was not in the text, so code gave it to a person",
    "held": "It held back although the text decides",
    "exercise": "It read exercise for general health too kindly",
    "food": "It read ordinary food as treatment",
    "letter": "It let a letter on the buyer's own word count",
    "wearable": "It missed that a wearable can count for a diagnosed disease",
    "memory": "Asked with no rule text, it misremembered the rule",
    "misread": "It had the passage and misread it",
}


class Bench:
    def __init__(self, data):
        def read(name):
            return json.loads((data / name).read_text())

        corpus = read("rules.json")
        self.read_on = corpus["read_on"]
        self.passages = {p["id"]: p for p in corpus["passages"]}
        self.products = read("products.json")
        labels = read("labels.json")
        self.labels, self.expected = labels["products"], labels["expected"]
        self.prices = read("prices.json")
        self.records = {}
        for line in (data / "answers.jsonl").read_text().splitlines():
            r = json.loads(line)
            self.records[r["call"], r["corpus"], r["product"]] = r
        self._runs = {}

    def _call(self, call, product_id, corpus):
        record = self.records[call, corpus, product_id]
        return record, rules.parse(record["raw"])

    def _cost(self, record):
        price = self.prices["models"][record["model"]]
        return rules.dollars(record["input_tokens"], record["output_tokens"], price)

    def _decide(self, way, product, corpus="full"):
        pid, reasons = product["id"], []
        if way == "cascade":
            record, answer = self._call("found", pid, corpus)
            second_record, second = self._call("reworded", pid, corpus)
            used = [record, second_record]
            reasons = rules.send_on(answer, second, product, record["given"], self.passages)
            if reasons:
                record, answer = self._call("large", pid, corpus)
                used.append(record)
        else:
            record, answer = self._call(way, pid, corpus)
            used = [record]
        grounded = way != "short"
        if grounded:
            place = rules.verdict(answer, record["given"], self.passages)
            found = rules.quote_found(answer, record["given"], self.passages)
        else:
            # No rule text was given, so there is nothing to hold the sentence against except the whole corpus.
            place = answer["place"]
            found = any(rules.quote_found({**answer, "passage": i}, [i], self.passages) for i in self.passages)
        return {"place": place, "answer": answer, "record": record, "used": used, "reasons": reasons,
                "quote_found": found}

    def _cause(self, way, product, got):
        label, said, place = self.labels[product["id"]], got["answer"]["place"], got["place"]
        truth, given = label["place"], got["record"]["given"]
        if truth == "person":
            return "silent"
        if way != "short":
            if label["passages"] and not set(label["passages"]) & set(given):
                return "search"
            if label["trap"] == "otc" and got["answer"]["passage"] in DEDUCTION_ONLY:
                return "deduction"
            if said != "person" and place == "person":
                return "quote"
        if place == "person":
            return "held"
        if label["trap"] in ("exercise", "food", "letter"):
            return label["trap"]
        if product["department"] == "wearable":
            return "wearable"
        return "memory" if way == "short" else "misread"

    def run(self, way):
        if way not in self._runs:
            self._runs[way] = self._run(way)
        return self._runs[way]

    def _run(self, way):
        rows, causes, cost, tokens_in, tokens_out = [], {}, 0.0, 0, 0
        for number, product in enumerate(self.products, 1):
            got = self._decide(way, product)
            expected = self.labels[product["id"]]["place"]
            cost += sum(self._cost(r) for r in got["used"])
            tokens_in += sum(r["input_tokens"] for r in got["used"])
            tokens_out += sum(r["output_tokens"] for r in got["used"])
            rows.append({"number": number, "name": product["name"], "department": product["department"],
                         "place": got["place"], "expected": expected, "sent_on": bool(got["reasons"]),
                         "quote_found": got["quote_found"]})
            if got["place"] != expected:
                causes.setdefault(self._cause(way, product, got), []).append(number)
        total = len(rows)
        return {
            "way": way,
            "title": WAYS[way],
            "products": rows,
            "right": sum(r["place"] == r["expected"] for r in rows),
            "wrong_yes": sum(r["place"] == "yes" and r["expected"] != "yes" for r in rows),
            "near_yes": sum(r["place"] == "condition" and r["expected"] == "no" for r in rows),
            "cost_per_1000": cost / total * 1000,
            "tokens_in": round(tokens_in / total),
            "tokens_out": round(tokens_out / total),
            "quotes_found": sum(r["quote_found"] for r in rows),
            "sent_on": sum(r["sent_on"] for r in rows),
            "mistakes": [{"cause": CAUSES[c], "products": causes[c]} for c in CAUSES if c in causes],
            "wearables": self._wearables(way),
            "search": self._search(way),
        }

    def _wearables(self, way):
        if way == "short":
            return []
        out = []
        for number, product in enumerate(self.products, 1):
            if product["department"] == "wearable":
                out.append({"number": number, "name": product["name"],
                            "before": self._decide(way, product, "before-q15")["place"],
                            "after": self._decide(way, product)["place"],
                            "expected": self.labels[product["id"]]["place"]})
        return out

    def _search(self, way):
        with_passage = [p for p in self.products if self.labels[p["id"]]["passages"]]
        found = sum(bool(set(self.labels[p["id"]]["passages"]) & set(self.records["found", "full", p["id"]]["given"]))
                    for p in with_passage)
        return {"found": found, "with_passage": len(with_passage), "without": len(self.products) - len(with_passage),
                "used": way != "short"}

    def compare(self, first, second):
        a = {p["number"] for p in self.run(first)["products"] if p["place"] == p["expected"]}
        b = {p["number"] for p in self.run(second)["products"] if p["place"] == p["expected"]}
        p = rules.exact_p(len(a - b), len(b - a))
        return {"first": WAYS[first], "second": WAYS[second], "only_first": len(a - b), "only_second": len(b - a),
                "p": p, "verdict": "too close to tell" if p >= 0.05 else "a real difference"}

    def expectations(self):
        out = []
        for way, title in WAYS.items():
            run, want = self.run(way), self.expected[way]
            claims = [{"text": f"{lo} to {hi} right", "found": f"{run[key]}", "held": lo <= run[key] <= hi}
                      for key, (lo, hi) in (("right", want["right"]),)]
            low, high = want["wrong_yes"]
            text = f"at least {low} wrong yes" if high == 80 else f"at most {high} wrong yes"
            claims.append({"text": text, "found": f"{run['wrong_yes']}", "held": low <= run["wrong_yes"] <= high})
            if way == "short":
                claims.append({"text": "quotes word for word for fewer than 20",
                               "found": f"{run['quotes_found']}", "held": run["quotes_found"] < 20})
            if way == "cascade":
                large = self.run("large")
                gap = large["right"] - run["right"]
                share = run["cost_per_1000"] / large["cost_per_1000"]
                claims.append({"text": "within 3 right of the larger model", "found": f"{abs(gap)} apart",
                               "held": gap <= 3})
                claims.append({"text": "under half its cost", "found": f"{share:.0%} of it", "held": share < 0.5})
            out.append({"way": way, "title": title, "sentence": want["sentence"], "claims": claims,
                        "right": run["right"], "wrong_yes": run["wrong_yes"], "cost_per_1000": run["cost_per_1000"]})
        return out

    def silent(self):
        products, guessed = [], {way: [] for way in WAYS}
        for number, product in enumerate(self.products, 1):
            if self.labels[product["id"]]["place"] == "person":
                products.append({"number": number, "name": product["name"]})
                for way in WAYS:
                    if self.run(way)["products"][number - 1]["place"] != "person":
                        guessed[way].append(number)
        return {"products": products, "guessed": guessed}

    def answer(self, way, number):
        product = self.products[number - 1]
        got = self._decide(way, product)
        passage = self.passages.get(got["answer"]["passage"])
        return {
            "way": way,
            "title": WAYS[way],
            "model": self.prices["models"][got["record"]["model"]]["name"],
            "place": got["place"],
            "model_said": got["answer"]["place"],
            "passage": passage["source"] if passage and way != "short" else "",
            "sentence": got["answer"]["sentence"],
            "quote_found": got["quote_found"],
            "sent_on": [SENT_ON[r] for r in got["reasons"]],
        }

    def _passage(self, pid):
        p = self.passages[pid]
        return {"source": p["source"], "title": p["title"], "text": p["text"], "url": p["url"],
                "historical": p.get("historical", False)}

    def product(self, number):
        product = self.products[number - 1]
        label = self.labels[product["id"]]
        searched = self.records["found", "full", product["id"]]["given"]
        return {
            "number": number,
            "name": product["name"],
            "department": product["department"],
            "text": product["text"],
            "expected": label["place"],
            # For a silent product there is no rule to show, only what search handed over.
            "rules": [self._passage(i) for i in label["passages"][:2]],
            "searched": [self._passage(i) for i in searched],
            "answers": [self.answer(way, number) for way in WAYS],
        }


@lru_cache
def load():
    return Bench(DATA)
