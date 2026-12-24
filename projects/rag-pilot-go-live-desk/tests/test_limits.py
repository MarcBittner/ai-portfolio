"""The largest input this desk accepts must fit in its small container, and odd input gets a sentence, not a crash."""
import random
import tracemalloc

import pytest
from fastapi.testclient import TestClient

from golive.index import MAX_PIECES, Index, TooManyPieces
from golive.main import app
from golive.models import Document, Question

client = TestClient(app)


@pytest.fixture
def w():
    return client.get("/api/sample").json()


def refused(w, path="run", **more):
    r = client.post(f"/api/{path}", json={"workspace": w, "trial": w.get("pilot", {}), **more})
    assert r.status_code == 422, r.text
    return r.json()["detail"]


def test_index_of_the_largest_vocabulary_stays_small():
    pick = random.Random(1)
    letters = "abcdefghijklmnopqrstuvwxyz"
    docs = [Document(id=f"d{n}", title="D", readers=["everyone"], text=" ".join(
        "".join(pick.choices(letters, k=3)) for _ in range(500))) for n in range(40)]
    tracemalloc.start()
    Index(docs, "overlap", []).rank(Question(id="q", text=docs[0].text[:80], team="T", expect="decline"), "vector", "off")
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    assert peak < 40_000_000


def test_vector_search_ranks_like_the_textbook_svd():
    """The memory-saving route must give the cosines of a plain truncated SVD."""
    import numpy as np

    from golive.desk import sample
    s = sample()
    index = Index(s.documents, "fixed", [])
    m = np.zeros((len(index.chunks), len(index.idf)))
    column = {word: n for n, word in enumerate(index.idf)}
    for row, weights in enumerate(index.weights):
        for word, value in weights.items():
            m[row, column[word]] = value
    _, _, axes = np.linalg.svd(m, full_matrices=False)
    vectors = m @ axes[:24].T
    vectors /= np.linalg.norm(vectors, axis=1, keepdims=True)
    for question in s.questions:
        words = index.words(question, "off")
        q = np.zeros(len(column))
        for word in words:
            if word in column:
                q[column[word]] = index.idf[word]
        q = axes[:24] @ q
        assert np.allclose(index._by_meaning(words), vectors @ (q / np.linalg.norm(q)), atol=1e-6)


def test_thousands_of_tiny_sections_are_refused(w):
    doc = Document(id="d", title="D", readers=["everyone"], text="#\na\n" * 1900)
    with pytest.raises(TooManyPieces):
        Index([doc], "sections", [])
    w["documents"][0]["text"] = "#\na\n" * 1900
    w["pilot"]["pieces"] = "sections"
    assert str(MAX_PIECES) in refused(w).replace(",", "")


@pytest.mark.parametrize("break_it,says", [
    (lambda w: w.update(days_left=-1), "Working days left must be 0 or more."),
    (lambda w: w["questions"][2].update(text=""), "Question 3: text must not be empty."),
    (lambda w: w["teams"][0].update(people=1.5), "Team 1: people must be a whole number."),
    (lambda w: w["documents"][1].update(title="x" * 81), "Document 2: title may have at most 80 characters."),
    (lambda w: w.update(cost_ceiling="a lot"), "Prompt cost ceiling must be a number."),
    (lambda w: w["effort"]["search"].update(both=61), "Work for Search, Vectors and keywords must be 60 or less."),
])
def test_refusals_use_the_words_on_the_screen(w, break_it, says):
    break_it(w)
    assert refused(w) == says


def test_team_cannot_take_the_word_that_opens_a_document_to_all(w):
    w["teams"].append({"name": "Everyone", "people": 1})
    assert "everyone" in refused(w).lower()


def test_pilot_file_without_optional_parts_comes_back_complete(w):
    del w["pilot"], w["name"]
    r = client.post("/api/open", json={"workspace": w})
    assert r.status_code == 200 and r.json()["pilot"]["passages"] == 3 and r.json()["name"]
    r = client.post("/api/open", json={"workspace": [1]})
    assert r.status_code == 422 and r.json()["detail"] == "The pilot is not in the form this desk saves."


def test_answers_are_not_kept_by_a_shared_cache(w):
    for r in (client.get("/api/sample"), client.post("/api/run", json={"workspace": w, "trial": w["pilot"]}),
              client.post("/api/run", content="{")):
        assert r.headers["cache-control"] == "private, no-store"


def test_no_server_address_looks_like_a_download():
    paths = [r.path for r in app.routes]
    assert not [p for p in paths if p.endswith((".csv", ".xlsx", ".pdf", ".zip", ".png"))]
