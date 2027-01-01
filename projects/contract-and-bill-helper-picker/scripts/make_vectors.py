"""Latent semantic vectors counted from the papers and invoice pages themselves, for passages and questions.

A trained embedding model could not be downloaded where this was built. Run: python scripts/make_vectors.py (needs scikit-learn)
"""

import hashlib
import json
import sys
from pathlib import Path

from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from helperpick import search  # noqa: E402

DIMENSIONS = 64


def main():
    passages = search.everything()
    texts = [search.indexed(p) for p in passages]
    questions = json.loads((ROOT / "src/helperpick/data/questions.json").read_text())["questions"]
    tfidf = TfidfVectorizer(sublinear_tf=True, stop_words="english", ngram_range=(1, 2))
    svd = TruncatedSVD(n_components=DIMENSIONS, random_state=0)
    of_passages = normalize(svd.fit_transform(tfidf.fit_transform(texts)))
    of_questions = normalize(svd.transform(tfidf.transform([q["text"] for q in questions])))
    out = {"method": f"latent semantic vectors, {DIMENSIONS} dimensions", "text_sha256": hashlib.sha256("\n".join(texts).encode()).hexdigest(),
           "passages": {p["id"]: [round(float(x), 4) for x in v] for p, v in zip(passages, of_passages, strict=True)},
           "questions": {q["id"]: [round(float(x), 4) for x in v] for q, v in zip(questions, of_questions, strict=True)}}
    search.VECTORS.write_text(json.dumps(out, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
