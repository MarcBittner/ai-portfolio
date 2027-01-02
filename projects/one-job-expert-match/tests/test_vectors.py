"""The plain Python placing of a text matches scikit-learn's, and the saved file belongs to these jobs."""
import sys
from pathlib import Path

import pytest

from onejob.corpus import corpus
from onejob.search import Search, fuse

sys.path.insert(0, str(Path(__file__).parent.parent / "tools"))


def test_same_place_as_scikit_learn():
    pytest.importorskip("sklearn")
    from make_vectors import fit

    tfidf, svd, _ = fit(corpus().jobs)
    query = "Led the move of a mainframe application to a cloud platform, led a help desk"
    ours = Search(corpus().jobs).embed(query)
    theirs = svd.transform(tfidf.transform([query]))[0]
    # The sign of a component may differ between library builds, so sizes are compared.
    assert [abs(v) for v in ours] == pytest.approx([abs(v) for v in theirs], abs=2e-3)


def test_rank_fusion():
    assert fuse(["a", "b"], ["b", "c"]) == ["b", "a", "c"]


def test_saved_vectors_cover_every_job():
    assert set(Search(corpus().jobs).vectors["jobs"]) == set(corpus().jobs)
