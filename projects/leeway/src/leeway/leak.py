"""Can the verdict be read from the text that is left? A bag-of-words classifier, trained on earlier years
and scored on the last earlier year. Run on the kept facts, on the sentences dropped, and on the whole text."""
import json
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

from . import adapter, cut


def probe(train_file: Path) -> dict:
    cases = [c for c in adapter.read(train_file) if c["has_facts"]]
    last = max(c["year"] for c in cases)
    fit, held = [c for c in cases if c["year"] < last], [c for c in cases if c["year"] == last]
    views = {
        "request_only": lambda c: next((s for s in cut.sentences(c["rationale"]) if cut.REQUEST.search(s)), ""),
        "kept_facts": lambda c: c["facts"],
        "dropped_sentences": lambda c: " ".join(s for s in cut.sentences(c["rationale"]) if not cut.keep(s)),
        "whole_text": lambda c: c["rationale"],
    }
    out = {"trained_on": len(fit), "scored_on": len(held), "scored_year": last, "auc": {}}
    for name, view in views.items():
        v = TfidfVectorizer(ngram_range=(1, 2), min_df=5, max_features=40000)
        x = v.fit_transform([view(c) for c in fit])
        m = LogisticRegression(C=4, max_iter=1000).fit(x, [c["approve"] for c in fit])
        out["auc"][name] = round(float(roc_auc_score([c["approve"] for c in held], m.predict_proba(v.transform([view(c) for c in held]))[:, 1])), 3)
        if name == "kept_facts":
            names, order = v.get_feature_names_out(), m.coef_[0].argsort()
            out["words_toward_deny"] = [str(names[i]) for i in order[:15]]
            out["words_toward_approve"] = [str(names[i]) for i in order[-15:][::-1]]
    return out


def write(train_file: Path, out: Path) -> None:
    out.write_text(json.dumps(probe(train_file)))
