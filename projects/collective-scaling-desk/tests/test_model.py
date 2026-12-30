import pytest

from scalingdesk import model
from scalingdesk.sample import run, sample


def fitted(alpha=2.0, bw=30.0, slow=None):
    return model.fit(model.parse(run(alpha, bw, slow or {}, 0), "x"), 8)


def test_fit_recovers_latency_and_bandwidth():
    f = fitted(2.0, 30.0)
    assert f["alpha_us"] == pytest.approx(2.0, rel=0.05)
    assert f["gbytes_s"] == pytest.approx(30.0, rel=0.05)
    assert not any(p["slow"] for p in f["points"])


def test_slow_sizes_are_named_and_do_not_drag_the_fit():
    f = fitted(slow={8192: 1.8, 32768: 1.6})
    assert [p["size"] for p in f["points"] if p["slow"]] == [8192, 32768]
    assert f["alpha_us"] == pytest.approx(2.0, rel=0.1)
    assert any("rendezvous" in c for c in model.checks(f, 400))


def test_low_latency_wins_serving_and_bandwidth_wins_training():
    s = sample()
    fa = model.fit(model.parse(s["a"], "a"), 8)
    fb = model.fit(model.parse(s["b"], "b"), 8)
    assert model.compare(fa, fb, "serving", s["serving"])[3]["faster"] == "A"
    big = dict(s["training"], overlap=0, compute_ms=100)
    assert model.compare(fa, fb, "training", big)[-1]["faster"] == "B"


def test_no_winner_inside_the_fit_error():
    f = fitted()
    rows = model.compare(f, f, "training", sample()["training"])
    assert {r["faster"] for r in rows} == {"too close"}


def test_one_gpu_spends_no_time_talking():
    assert model.serving_step(fitted(), 1, sample()["serving"])["comm_ms"] == 0


@pytest.mark.parametrize("text,word", [("8 1\nbad line", "line 2"), ("8 1\n16 2", "at least 4"), ("8 -1", "range")])
def test_bad_input_names_the_field_and_line(text, word):
    with pytest.raises(ValueError, match=f"Fabric A.*{word}"):
        model.parse(text, "Fabric A")


def test_a_slow_first_size_does_not_set_the_latency():
    f = fitted(slow={8: 2.0})
    assert f["alpha_us"] == pytest.approx(2.0, rel=0.1)
    assert [p["size"] for p in f["points"] if p["slow"]] == [8]
