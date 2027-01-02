"""Learns the meaning vectors with scikit-learn and writes them. Run: python tools/train.py"""

import json
from pathlib import Path

from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

from meaningcheck.engine import DATA, read
from meaningcheck.text import words

HERE = Path(__file__).parent
SKIP = {"a", "an", "and", "for", "in", "me", "of", "or", "something", "the", "to", "with"}


def tokens(text):
    return [w for w in words(text) if w not in SKIP]


def learn(texts, dims):
    tfidf = TfidfVectorizer(analyzer=tokens)
    svd = TruncatedSVD(n_components=dims, algorithm="arpack", random_state=0)
    docs = normalize(svd.fit_transform(tfidf.fit_transform(texts)))
    vocab = {w: tfidf.idf_[i] * svd.components_[:, i] for w, i in tfidf.vocabulary_.items()}
    return vocab, docs


def main():
    catalog = read("catalog.json")
    log = json.loads((HERE / "past_searches.json").read_text())
    texts = [" ".join([p["name"], p["text"], *log[p["id"]]]) for p in catalog]
    vocab, docs = learn(texts, 80)
    out = {
        "words": {w: [round(float(x), 5) for x in v] for w, v in sorted(vocab.items())},
        "products": {p["id"]: [round(float(x), 5) for x in d] for p, d in zip(catalog, docs, strict=True)},
    }
    (DATA / "vectors.json").write_text(json.dumps(out, separators=(",", ":")) + "\n")
    print(len(out["words"]), "words", len(out["products"]), "products")


if __name__ == "__main__":
    main()
