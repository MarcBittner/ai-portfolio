"""Latent semantic analysis of the job texts, computed once and saved as data/vectors.json."""
import json
import sys
from pathlib import Path

from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
from onejob.corpus import DATA  # noqa: E402
from onejob.search import job_text  # noqa: E402


def fit(jobs: dict):
    tfidf = TfidfVectorizer(sublinear_tf=True, stop_words="english", min_df=2)
    matrix = tfidf.fit_transform([job_text(jobs[k]) for k in sorted(jobs)])
    svd = TruncatedSVD(n_components=64, random_state=27, algorithm="arpack")
    return tfidf, svd, svd.fit_transform(matrix)


def main():
    people = json.loads((DATA / "network.json").read_text())["people"]
    jobs = {j["id"]: j for p in people for j in p["jobs"]}
    tfidf, svd, docs = fit(jobs)
    out = {
        "vocabulary": list(tfidf.get_feature_names_out()),
        "idf": [round(float(v), 5) for v in tfidf.idf_],
        "components": [[round(float(v), 5) for v in row] for row in svd.components_],
        "jobs": {k: [round(float(v), 5) for v in docs[i]] for i, k in enumerate(sorted(jobs))},
    }
    (DATA / "vectors.json").write_text(json.dumps(out, separators=(",", ":")) + "\n")
    print(len(out["vocabulary"]), "words,", len(out["jobs"]), "jobs")


if __name__ == "__main__":
    main()
